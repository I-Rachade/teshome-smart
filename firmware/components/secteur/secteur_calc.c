#include "secteur_calc.h"

#include <string.h>

void secteur_det_init(secteur_det_t *d)
{
    memset(d, 0, sizeof(*d));
}

bool secteur_det_tick(secteur_det_t *d, bool low, uint32_t now_ms)
{
    if (low) {
        if (!d->active) {
            d->active = true;
            d->active_since_ms = now_ms;
        }
        d->last_low_ms = now_ms;
    } else if (d->active && (uint32_t)(now_ms - d->last_low_ms) >= SECTEUR_COUPURE_MS) {
        d->active = false;
    }

    if (!d->present && d->active && (uint32_t)(now_ms - d->active_since_ms) >= SECTEUR_RETOUR_MS) {
        d->present = true;
        d->seen = true;
        d->changed_ms = now_ms;
        return true;
    }
    if (d->present && !d->active) {
        d->present = false;
        d->changed_ms = now_ms;
        return true;
    }
    return false;
}

secteur_state_t secteur_combine(bool input_wired, bool input_present, secteur_state_t converter,
                                uint32_t converter_age_ms)
{
    if (input_wired) {
        return input_present ? SECTEUR_PRESENT : SECTEUR_COUPE;
    }
    if (converter != SECTEUR_INCONNU && converter_age_ms <= SECTEUR_CONV_MAX_AGE_MS) {
        return converter;
    }
    return SECTEUR_INCONNU;
}

void secteur_led(secteur_state_t s, bool *green_on, bool *red_on)
{
    *green_on = s == SECTEUR_PRESENT;
    *red_on = s == SECTEUR_COUPE;
}
