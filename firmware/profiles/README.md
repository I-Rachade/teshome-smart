# Profils Felicity

Un profil décrit comment lire une famille de convertisseurs Felicity : vitesse, adresse Modbus et
registres à lire. Le firmware convertit chaque registre vers la mesure commune (SOC, réseau présent,
PV, consommation) utilisée par les règles.

Aucun profil n'est encore rempli : les adresses de registres doivent venir de la documentation
« Modbus protocol » de Felicity pour chaque gamme, puis être vérifiées sur un vrai convertisseur.
Ne jamais deviner une adresse.

## Format

```json
{
  "name": "t-rex-10k",
  "models": ["T-REX-10KLP3G01"],
  "baud": 2400,
  "slave": 1,
  "grid_min_v": 170,
  "regs": [
    { "field": "soc",       "function": 3, "address": null, "type": "u16", "scale": 1 },
    { "field": "grid_v",    "function": 3, "address": null, "type": "u16", "scale": 0.1 },
    { "field": "pv_w",      "function": 3, "address": null, "type": "u16", "scale": 1 },
    { "field": "load_w",    "function": 3, "address": null, "type": "u16", "scale": 1 }
  ],
  "source": "lien vers la documentation Felicity utilisée",
  "verified_on": "modèle et numéro de série du convertisseur de test, date"
}
```

| Champ `field` | Sens |
| --- | --- |
| `soc` | Batterie en % |
| `grid_v` | Tension réseau en V : réseau présent si ≥ `grid_min_v` |
| `grid_flag` | Registre d'état : réseau présent si `valeur & grid_mask` ≠ 0 |
| `pv_w` | Production PV en W (plusieurs registres s'additionnent) |
| `load_w` | Consommation de la maison en W |

`type` : `u16`, `s16`, `u32`, `s32` (32 bits = deux registres, mot fort en premier).

Sources publiques déjà trouvées : [ha_felicity](https://github.com/partach/ha_felicity) (T-REX, 2400 et
9600 bauds), [Felicity-Inverter-Monitor](https://github.com/dj-nitehawk/Felicity-Inverter-Monitor)
(port RS232 sur la gamme off-grid).
