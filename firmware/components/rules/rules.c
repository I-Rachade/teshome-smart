#include "rules.h"

#include <string.h>

rules_config_t rules_default_config(void)
{
    rules_config_t c;
    memset(&c, 0, sizeof(c));
    c.shed_soc[PRIO_ESSENTIEL] = 0; /* jamais */
    c.shed_soc[PRIO_CONFORT] = 30;
    c.shed_soc[PRIO_GROS] = 60;
    c.shed_soc[PRIO_CLIM] = 101; /* dès la coupure */
    c.hysteresis = 10;
    c.restore_stagger_ms = 30000;
    c.surplus_soc = 95;
    c.surplus_w = 1500;
    c.soc_source = SOC_SOURCE_AUTO;
    /* Batterie lithium LiFePO4 48 V (16 cellules), tension au repos. À régler pour chaque batterie. */
    static const rules_vpoint_t lfp48[] = {{44000, 0}, {48000, 10}, {50400, 20}, {51200, 30}, {51600, 40},
                                           {52000, 60}, {52400, 80}, {53200, 95}, {54400, 100}};
    c.n_vcurve = (uint8_t)(sizeof(lfp48) / sizeof(lfp48[0]));
    memcpy(c.vcurve, lfp48, sizeof(lfp48));
    return c;
}

void rules_init(rules_engine_t *eng, const rules_config_t *cfg)
{
    memset(eng, 0, sizeof(*eng));
    eng->cfg = *cfg;
    eng->grid_was_present = true;
}

int rules_soc_from_voltage(const rules_config_t *cfg, uint32_t mv)
{
    uint8_t n = cfg->n_vcurve;
    if (mv == 0 || n < 2 || n > RULES_VCURVE_MAX) {
        return -1;
    }
    const rules_vpoint_t *p = cfg->vcurve;
    for (uint8_t i = 1; i < n; i++) {
        if (p[i].mv <= p[i - 1].mv || p[i].soc < p[i - 1].soc) {
            return -1; /* courbe mal formée : on ne devine pas */
        }
    }
    if (mv <= p[0].mv) {
        return p[0].soc;
    }
    if (mv >= p[n - 1].mv) {
        return p[n - 1].soc;
    }
    for (uint8_t i = 1; i < n; i++) {
        if (mv <= p[i].mv) {
            uint32_t span = (uint32_t)(p[i].mv - p[i - 1].mv);
            uint32_t num = (uint32_t)(p[i].soc - p[i - 1].soc) * (mv - p[i - 1].mv);
            return p[i - 1].soc + (int)((num + span / 2) / span);
        }
    }
    return p[n - 1].soc;
}

int rules_effective_soc(const rules_config_t *cfg, const rules_energy_t *e)
{
    int from_v = rules_soc_from_voltage(cfg, e->battery_mv);
    int from_inv = e->soc_unknown ? -1 : (e->soc > 100 ? 100 : e->soc);
    switch (cfg->soc_source) {
    case SOC_SOURCE_INVERTER:
        return from_inv;
    case SOC_SOURCE_VOLTAGE:
        return from_v;
    default:
        return from_inv >= 0 ? from_inv : from_v;
    }
}

/* Comparaison tolérante au retour à zéro du compteur de millisecondes (environ 49 jours). */
static bool before(uint32_t a, uint32_t b) { return (int32_t)(a - b) < 0; }

static bool is_manual(const rules_device_t *d, uint32_t now_ms) { return before(now_ms, d->manual_until_ms); }

static bool valid_prio(rules_priority_t p) { return p >= PRIO_ESSENTIEL && p <= RULES_PRIO_MAX; }

typedef struct {
    rules_action_t *out;
    size_t max;
    size_t n;
} sink_t;

static bool emit(sink_t *s, rules_device_t *d, rules_action_kind_t kind, rules_reason_t reason)
{
    if (s->n >= s->max) {
        return false; /* plus de place : le reste sera traité à la prochaine évaluation */
    }
    s->out[s->n].device_id = d->id;
    s->out[s->n].kind = kind;
    s->out[s->n].reason = reason;
    s->n++;
    d->is_on = (kind == ACTION_ON);
    return true;
}

static void shed_without_grid(rules_engine_t *eng, int soc, uint32_t now_ms, rules_device_t *devs, size_t n,
                              sink_t *s)
{
    const rules_config_t *c = &eng->cfg;
    for (size_t i = 0; i < n; i++) {
        rules_device_t *d = &devs[i];
        if (!valid_prio(d->priority) || is_manual(d, now_ms)) {
            continue;
        }
        uint8_t thr = c->shed_soc[d->priority];
        if (thr == 0) {
            continue;
        }
        /* Pourcentage inconnu : seule la coupure « dès la coupure du réseau » s'applique. */
        if (soc < 0 && thr <= 100) {
            continue;
        }
        if (d->is_on && (thr > 100 || soc < thr)) {
            if (emit(s, d, ACTION_OFF, thr > 100 ? REASON_GRID_LOST : REASON_LOW_SOC)) {
                d->shed_by_rule = true;
                d->on_by_surplus = false;
            }
        } else if (d->shed_by_rule && !d->is_on && thr <= 100 && soc >= thr + c->hysteresis) {
            if (emit(s, d, ACTION_ON, REASON_SOC_RECOVERED)) {
                d->shed_by_rule = false;
            }
        }
    }
}

static void restore_with_grid(rules_engine_t *eng, uint32_t now_ms, rules_device_t *devs, size_t n, sink_t *s)
{
    if (eng->has_last_restore && before(now_ms, eng->last_restore_ms + eng->cfg.restore_stagger_ms)) {
        return;
    }
    /* Un seul appareil à la fois, le plus prioritaire d'abord, pour éviter un pic au retour du réseau. */
    rules_device_t *best = NULL;
    for (size_t i = 0; i < n; i++) {
        rules_device_t *d = &devs[i];
        if (!d->shed_by_rule || is_manual(d, now_ms)) {
            continue;
        }
        if (best == NULL || d->priority < best->priority) {
            best = d;
        }
    }
    if (best != NULL && emit(s, best, ACTION_ON, REASON_GRID_BACK)) {
        best->shed_by_rule = false;
        eng->last_restore_ms = now_ms;
        eng->has_last_restore = true;
    }
}

static void surplus(rules_engine_t *eng, const rules_energy_t *e, int soc, uint32_t now_ms, rules_device_t *devs,
                    size_t n, sink_t *s)
{
    const rules_config_t *c = &eng->cfg;
    int32_t extra = e->pv_w - e->load_w;
    /* Sans pourcentage connu, on n'allume rien en plus, et on éteint ce que le surplus avait allumé. */
    bool enough = soc >= 0 && soc >= c->surplus_soc && extra >= c->surplus_w;
    bool too_low = soc < 0 || soc + c->hysteresis < c->surplus_soc || extra < 0;

    for (size_t i = 0; i < n; i++) {
        rules_device_t *d = &devs[i];
        if (!d->surplus_load || d->shed_by_rule || is_manual(d, now_ms)) {
            continue;
        }
        if (enough && !d->is_on) {
            /* Un seul par évaluation : sa consommation réduit le surplus de la mesure suivante. */
            if (emit(s, d, ACTION_ON, REASON_SURPLUS_ON)) {
                d->on_by_surplus = true;
            }
            return;
        }
        if (too_low && d->is_on && d->on_by_surplus) {
            if (emit(s, d, ACTION_OFF, REASON_SURPLUS_OFF)) {
                d->on_by_surplus = false;
            }
            return;
        }
    }
}

size_t rules_evaluate(rules_engine_t *eng, const rules_energy_t *energy, uint32_t now_ms,
                      rules_device_t *devices, size_t n_devices, rules_action_t *out, size_t max_out)
{
    sink_t s = {.out = out, .max = max_out, .n = 0};
    if (eng == NULL || energy == NULL || devices == NULL || out == NULL || !energy->valid) {
        return 0; /* pas de mesure fiable : on ne touche à rien */
    }
    if (energy->grid_present && !eng->grid_was_present) {
        eng->has_last_restore = false; /* le premier rallumage part tout de suite */
    }
    int soc = rules_effective_soc(&eng->cfg, energy);
    if (energy->grid_present) {
        restore_with_grid(eng, now_ms, devices, n_devices, &s);
    } else {
        shed_without_grid(eng, soc, now_ms, devices, n_devices, &s);
    }
    surplus(eng, energy, soc, now_ms, devices, n_devices, &s);
    eng->grid_was_present = energy->grid_present;
    return s.n;
}
