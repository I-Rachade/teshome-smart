#include "vbat.h"

#include <stdatomic.h>

#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs.h"

#include "vbat_calc.h"

#define ADS1115_ADDR 0x48
#define ADS1115_REG_CONVERSION 0x00
#define ADS1115_REG_CONFIG 0x01
/* Conversion unique, AIN0 − AIN1, ±4,096 V, 8 mesures par seconde (moyenne sur 125 ms, ce qui gomme
 * l'ondulation à 100 Hz du convertisseur), comparateur désactivé. */
#define ADS1115_CFG_HI 0x83
#define ADS1115_CFG_LO 0x03
#define ADS1115_CONV_MS 140
#define I2C_TIMEOUT_MS 50
#define ADC_SAMPLES 16

static const char *TAG = "vbat";

static i2c_master_dev_handle_t s_ads;
static adc_oneshot_unit_handle_t s_adc;
static adc_channel_t s_adc_chan;
static adc_cali_handle_t s_adc_cali;
static vbat_filter_t s_filter;
static vbat_cal_t s_cal;
static portMUX_TYPE s_lock = portMUX_INITIALIZER_UNLOCKED;
static atomic_uint_least32_t s_raw_mv;  /* lissée, avant étalonnage */
static atomic_uint_least32_t s_mv;      /* lissée et étalonnée */
static atomic_int s_source = VBAT_SOURCE_NONE;
static bool s_started;

static vbat_cal_t cal_get(void)
{
    taskENTER_CRITICAL(&s_lock);
    vbat_cal_t c = s_cal;
    taskEXIT_CRITICAL(&s_lock);
    return c;
}

static void cal_set(vbat_cal_t c)
{
    taskENTER_CRITICAL(&s_lock);
    s_cal = c;
    taskEXIT_CRITICAL(&s_lock);
}

static void cal_load(void)
{
    vbat_cal_t c = vbat_cal_default();
    nvs_handle_t h;
    if (nvs_open("vbat", NVS_READONLY, &h) == ESP_OK) {
        int32_t gain = 0;
        int32_t offset = 0;
        if (nvs_get_i32(h, "gain_ppm", &gain) == ESP_OK && nvs_get_i32(h, "offset_mv", &offset) == ESP_OK &&
            gain >= VBAT_CAL_UNITY_PPM - VBAT_CAL_MAX_DEV_PPM && gain <= VBAT_CAL_UNITY_PPM + VBAT_CAL_MAX_DEV_PPM) {
            c.gain_ppm = gain;
            c.offset_mv = offset;
        }
        nvs_close(h);
    }
    cal_set(c);
}

static esp_err_t cal_save(vbat_cal_t c)
{
    nvs_handle_t h;
    esp_err_t err = nvs_open("vbat", NVS_READWRITE, &h);
    if (err != ESP_OK) {
        return err;
    }
    err = nvs_set_i32(h, "gain_ppm", c.gain_ppm);
    if (err == ESP_OK) {
        err = nvs_set_i32(h, "offset_mv", c.offset_mv);
    }
    if (err == ESP_OK) {
        err = nvs_commit(h);
    }
    nvs_close(h);
    return err;
}

static bool ads1115_read(uint32_t *raw_mv)
{
    const uint8_t start[3] = {ADS1115_REG_CONFIG, ADS1115_CFG_HI, ADS1115_CFG_LO};
    if (i2c_master_transmit(s_ads, start, sizeof(start), I2C_TIMEOUT_MS) != ESP_OK) {
        return false;
    }
    vTaskDelay(pdMS_TO_TICKS(ADS1115_CONV_MS));
    const uint8_t reg = ADS1115_REG_CONVERSION;
    uint8_t buf[2];
    if (i2c_master_transmit_receive(s_ads, &reg, 1, buf, sizeof(buf), I2C_TIMEOUT_MS) != ESP_OK) {
        return false;
    }
    int16_t raw = (int16_t)(((uint16_t)buf[0] << 8) | buf[1]);
    *raw_mv = vbat_ads1115_to_raw_mv(raw);
    return true;
}

static bool adc_read(uint32_t *raw_mv)
{
    int sum = 0;
    for (int i = 0; i < ADC_SAMPLES; i++) {
        int raw = 0;
        if (adc_oneshot_read(s_adc, s_adc_chan, &raw) != ESP_OK) {
            return false;
        }
        int mv = 0;
        if (s_adc_cali == NULL || adc_cali_raw_to_voltage(s_adc_cali, raw, &mv) != ESP_OK) {
            return false;
        }
        sum += mv;
    }
    int32_t pin_uv = (int32_t)(((int64_t)sum * 1000) / ADC_SAMPLES);
    *raw_mv = vbat_pin_uv_to_raw_mv(pin_uv);
    return true;
}

static void vbat_task(void *arg)
{
    (void)arg;
    int last_source = -1;
    for (;;) {
        uint32_t raw_mv = 0;
        int source = VBAT_SOURCE_NONE;
        if (s_ads != NULL && ads1115_read(&raw_mv)) {
            source = VBAT_SOURCE_ADS1115;
        } else if (s_adc != NULL && adc_read(&raw_mv)) {
            source = VBAT_SOURCE_ADC_INTERNE;
        }
        if (source != last_source) {
            /* Les deux ADC n'ont pas la même erreur : on repart d'un filtre vide pour éviter un faux palier. */
            vbat_filter_reset(&s_filter);
            ESP_LOGI(TAG, "source de mesure : %d", source);
            last_source = source;
        }
        uint32_t smooth = vbat_filter_push(&s_filter, raw_mv);
        vbat_cal_t cal = cal_get();
        atomic_store(&s_raw_mv, smooth);
        atomic_store(&s_mv, vbat_apply_cal(smooth, &cal));
        atomic_store(&s_source, atomic_load(&s_mv) ? source : VBAT_SOURCE_NONE);
        vTaskDelay(pdMS_TO_TICKS(source == VBAT_SOURCE_ADS1115 ? 1000 - ADS1115_CONV_MS : 1000));
    }
}

static void ads1115_init(const vbat_config_t *cfg)
{
    i2c_master_bus_handle_t bus = cfg->i2c_bus;
    if (bus == NULL) {
        const i2c_master_bus_config_t bus_cfg = {
            .i2c_port = -1,
            .sda_io_num = cfg->sda_pin,
            .scl_io_num = cfg->scl_pin,
            .clk_source = I2C_CLK_SRC_DEFAULT,
            .glitch_ignore_cnt = 7,
        };
        if (i2c_new_master_bus(&bus_cfg, &bus) != ESP_OK) {
            ESP_LOGW(TAG, "bus I2C indisponible");
            return;
        }
    }
    if (i2c_master_probe(bus, ADS1115_ADDR, I2C_TIMEOUT_MS) != ESP_OK) {
        ESP_LOGW(TAG, "ADS1115 absent : mesure par l'ADC interne, moins précise");
        return;
    }
    const i2c_device_config_t dev_cfg = {
        .dev_addr_length = I2C_ADDR_BIT_LEN_7,
        .device_address = ADS1115_ADDR,
        .scl_speed_hz = 100000,
    };
    if (i2c_master_bus_add_device(bus, &dev_cfg, &s_ads) != ESP_OK) {
        s_ads = NULL;
    }
}

static void adc_init(int gpio)
{
    adc_unit_t unit;
    if (adc_oneshot_io_to_channel(gpio, &unit, &s_adc_chan) != ESP_OK) {
        ESP_LOGW(TAG, "IO%d n'est pas une entrée ADC", gpio);
        return;
    }
    const adc_oneshot_unit_init_cfg_t unit_cfg = {.unit_id = unit};
    if (adc_oneshot_new_unit(&unit_cfg, &s_adc) != ESP_OK) {
        s_adc = NULL;
        return;
    }
    const adc_oneshot_chan_cfg_t chan_cfg = {.atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_DEFAULT};
    if (adc_oneshot_config_channel(s_adc, s_adc_chan, &chan_cfg) != ESP_OK) {
        adc_oneshot_del_unit(s_adc);
        s_adc = NULL;
        return;
    }
#if ADC_CALI_SCHEME_CURVE_FITTING_SUPPORTED
    const adc_cali_curve_fitting_config_t cali_cfg = {
        .unit_id = unit,
        .chan = s_adc_chan,
        .atten = ADC_ATTEN_DB_12,
        .bitwidth = ADC_BITWIDTH_DEFAULT,
    };
    if (adc_cali_create_scheme_curve_fitting(&cali_cfg, &s_adc_cali) != ESP_OK) {
        s_adc_cali = NULL;
    }
#endif
}

esp_err_t vbat_start(const vbat_config_t *cfg)
{
    if (s_started) {
        return ESP_ERR_INVALID_STATE;
    }
    const vbat_config_t def = VBAT_CONFIG_DEFAULT();
    if (cfg == NULL) {
        cfg = &def;
    }
    cal_load();
    vbat_filter_reset(&s_filter);
    ads1115_init(cfg);
    if (cfg->adc_gpio >= 0) {
        adc_init(cfg->adc_gpio);
    }
    if (xTaskCreate(vbat_task, "vbat", 3072, NULL, 4, NULL) != pdPASS) {
        return ESP_ERR_NO_MEM;
    }
    s_started = true;
    return ESP_OK;
}

uint32_t vbat_latest_mv(void)
{
    return atomic_load(&s_mv);
}

vbat_source_t vbat_source(void)
{
    return (vbat_source_t)atomic_load(&s_source);
}

esp_err_t vbat_calibrate(uint32_t reference_mv)
{
    uint32_t raw_mv = atomic_load(&s_raw_mv);
    if (raw_mv == 0) {
        return ESP_ERR_INVALID_STATE;
    }
    vbat_cal_t c;
    if (!vbat_cal_from_reference(raw_mv, reference_mv, &c)) {
        return ESP_ERR_INVALID_ARG;
    }
    esp_err_t err = cal_save(c);
    if (err != ESP_OK) {
        return err;
    }
    cal_set(c);
    ESP_LOGI(TAG, "étalonnage : gain %ld ppm", (long)c.gain_ppm);
    return ESP_OK;
}

esp_err_t vbat_calibration_reset(void)
{
    vbat_cal_t c = vbat_cal_default();
    esp_err_t err = cal_save(c);
    if (err == ESP_OK) {
        cal_set(c);
    }
    return err;
}
