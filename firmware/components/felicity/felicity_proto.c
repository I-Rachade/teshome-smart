#include <string.h>

#include "felicity.h"

uint16_t modbus_crc16(const uint8_t *buf, size_t len)
{
    uint16_t crc = 0xFFFF;
    for (size_t i = 0; i < len; i++) {
        crc ^= buf[i];
        for (int b = 0; b < 8; b++) {
            crc = (crc & 1) ? (uint16_t)((crc >> 1) ^ 0xA001) : (uint16_t)(crc >> 1);
        }
    }
    return crc;
}

size_t modbus_build_read(uint8_t slave, uint8_t function, uint16_t address, uint16_t count, uint8_t out[8])
{
    out[0] = slave;
    out[1] = function;
    out[2] = (uint8_t)(address >> 8);
    out[3] = (uint8_t)(address & 0xFF);
    out[4] = (uint8_t)(count >> 8);
    out[5] = (uint8_t)(count & 0xFF);
    uint16_t crc = modbus_crc16(out, 6);
    out[6] = (uint8_t)(crc & 0xFF); /* le CRC Modbus est envoyé octet faible d'abord */
    out[7] = (uint8_t)(crc >> 8);
    return 8;
}

int modbus_parse_read(const uint8_t *frame, size_t len, uint8_t slave, uint8_t function, uint16_t *regs,
                      size_t max_regs)
{
    if (frame == NULL || len < 5 || frame[0] != slave) {
        return -1;
    }
    uint16_t crc = modbus_crc16(frame, len - 2);
    if (frame[len - 2] != (crc & 0xFF) || frame[len - 1] != (crc >> 8)) {
        return -1;
    }
    if (frame[1] == (uint8_t)(function | 0x80)) {
        return -2;
    }
    if (frame[1] != function) {
        return -1;
    }
    size_t bytes = frame[2];
    if (bytes % 2 != 0 || len != 3 + bytes + 2 || bytes / 2 > max_regs) {
        return -1;
    }
    for (size_t i = 0; i < bytes / 2; i++) {
        regs[i] = (uint16_t)((frame[3 + 2 * i] << 8) | frame[4 + 2 * i]);
    }
    return (int)(bytes / 2);
}

uint16_t felicity_reg_words(felicity_type_t type) { return (type == FEL_U32 || type == FEL_S32) ? 2 : 1; }

static float raw_value(felicity_type_t type, uint16_t w0, uint16_t w1)
{
    switch (type) {
    case FEL_S16:
        return (float)(int16_t)w0;
    case FEL_U32:
        return (float)(((uint32_t)w0 << 16) | w1);
    case FEL_S32:
        return (float)(int32_t)(((uint32_t)w0 << 16) | w1);
    case FEL_U16:
    default:
        return (float)w0;
    }
}

void felicity_decode(const felicity_profile_t *p, const uint16_t *raw, const uint16_t *raw2, rules_energy_t *out)
{
    memset(out, 0, sizeof(*out));
    bool has_soc = false, has_grid = false;
    float pv = 0;
    for (size_t i = 0; i < p->n_regs && i < FELICITY_MAX_REGS; i++) {
        const felicity_reg_t *r = &p->regs[i];
        float v = raw_value(r->type, raw[i], raw2 ? raw2[i] : 0) * r->scale;
        switch (r->field) {
        case FEL_FIELD_SOC:
            out->soc = v < 0 ? 0 : (v > 100 ? 100 : (uint8_t)(v + 0.5f));
            has_soc = true;
            break;
        case FEL_FIELD_GRID_V:
            out->grid_present = v >= p->grid_min_v;
            has_grid = true;
            break;
        case FEL_FIELD_GRID_FLAG:
            out->grid_present = (raw[i] & r->grid_mask) != 0;
            has_grid = true;
            break;
        case FEL_FIELD_PV_W:
            pv += v;
            break;
        case FEL_FIELD_LOAD_W:
            out->load_w = (int32_t)v;
            break;
        }
    }
    out->pv_w = (int32_t)pv;
    /* Sans état du réseau, la mesure ne sert pas aux règles. Sans SOC, les règles prennent la tension
     * de la batterie mesurée par le boîtier (battery_mv, rempli par main). */
    out->soc_unknown = !has_soc;
    out->valid = has_grid;
}
