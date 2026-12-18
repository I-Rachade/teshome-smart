#include "vbat_calc.h"

#include <string.h>

vbat_cal_t vbat_cal_default(void)
{
    vbat_cal_t c = {.gain_ppm = VBAT_CAL_UNITY_PPM, .offset_mv = 0};
    return c;
}

uint32_t vbat_pin_uv_to_raw_mv(int32_t pin_uv)
{
    if (pin_uv <= 0) {
        return 0;
    }
    /* batterie = broche × (R8 + R9) / R9 ; arrondi au millivolt le plus proche */
    int64_t uv = (int64_t)pin_uv * (VBAT_R_TOP_OHM + VBAT_R_BOTTOM_OHM) / VBAT_R_BOTTOM_OHM;
    return (uint32_t)((uv + 500) / 1000);
}

uint32_t vbat_ads1115_to_raw_mv(int16_t raw)
{
    if (raw <= 0) {
        return 0;
    }
    int64_t pin_nv = (int64_t)raw * VBAT_ADS_LSB_NV;
    return vbat_pin_uv_to_raw_mv((int32_t)(pin_nv / 1000));
}

uint32_t vbat_apply_cal(uint32_t raw_mv, const vbat_cal_t *cal)
{
    if (raw_mv == 0) {
        return 0;
    }
    int64_t mv = ((int64_t)raw_mv * cal->gain_ppm + VBAT_CAL_UNITY_PPM / 2) / VBAT_CAL_UNITY_PPM + cal->offset_mv;
    if (mv < VBAT_MIN_VALID_MV || mv > VBAT_MAX_VALID_MV) {
        return 0;
    }
    return (uint32_t)mv;
}

bool vbat_cal_from_reference(uint32_t raw_mv, uint32_t reference_mv, vbat_cal_t *out)
{
    if (raw_mv < VBAT_MIN_VALID_MV || raw_mv > VBAT_MAX_VALID_MV) {
        return false;
    }
    if (reference_mv < VBAT_MIN_VALID_MV || reference_mv > VBAT_MAX_VALID_MV) {
        return false;
    }
    int64_t gain = ((int64_t)reference_mv * VBAT_CAL_UNITY_PPM + raw_mv / 2) / raw_mv;
    if (gain < VBAT_CAL_UNITY_PPM - VBAT_CAL_MAX_DEV_PPM || gain > VBAT_CAL_UNITY_PPM + VBAT_CAL_MAX_DEV_PPM) {
        return false;
    }
    out->gain_ppm = (int32_t)gain;
    out->offset_mv = 0;
    return true;
}

void vbat_filter_reset(vbat_filter_t *f)
{
    memset(f, 0, sizeof(*f));
}

static uint32_t median(const uint32_t *v, uint8_t n)
{
    uint32_t s[5];
    memcpy(s, v, n * sizeof(uint32_t));
    for (uint8_t i = 1; i < n; i++) {
        uint32_t x = s[i];
        uint8_t j = i;
        while (j > 0 && s[j - 1] > x) {
            s[j] = s[j - 1];
            j--;
        }
        s[j] = x;
    }
    return s[n / 2];
}

uint32_t vbat_filter_push(vbat_filter_t *f, uint32_t raw_mv)
{
    if (raw_mv == 0) {
        vbat_filter_reset(f);
        return 0;
    }
    f->window[f->pos] = raw_mv;
    f->pos = (uint8_t)((f->pos + 1) % 5);
    if (f->count < 5) {
        f->count++;
    }
    uint32_t med = median(f->window, f->count);
    if (!f->has_ema) {
        f->ema_x16 = med * 16;
        f->has_ema = true;
    } else {
        /* ema += (med − ema) / 8, calculé sur la valeur × 16 */
        int64_t ema = f->ema_x16;
        ema += ((int64_t)med * 16 - ema) / 8;
        f->ema_x16 = (uint32_t)ema;
    }
    return (f->ema_x16 + 8) / 16;
}
