# Protocole boîtier ↔ cloud (version 1)

Le boîtier ouvre lui-même une WebSocket TLS vers `wss://cloud.tes-home.com/hub/connect?serial=<SERIE>`.
Aucun port n'est ouvert chez le client. Côté cloud, un Durable Object par boîtier (`HubConnection`)
garde la liaison. Tous les messages sont du JSON texte, 16 Ko au plus, 60 messages par 10 s au plus.

## Identité du boîtier

- En usine, le boîtier crée une paire de clés **ECDSA P-256**. La clé privée reste dans le boîtier
  (NVS chiffrée, flash chiffrée et Secure Boot sur les boîtiers de série). Elle n'est jamais copiée ailleurs.
- L'atelier enregistre la clé publique (SPKI DER en base64) et le numéro de série avec
  `POST /api/admin/hubs` (derrière Cloudflare Access), avec le **code de réclamation** imprimé dans le QR code.
  Le cloud ne garde que l'empreinte SHA-256 du code.
- Une fuite de la base ne permet donc ni de se faire passer pour un boîtier, ni de réclamer un boîtier.
- Un boîtier volé ou compromis est révoqué (`POST /api/admin/hubs/<serie>/revoke`) : il ne peut plus se connecter.

## Ouverture de la liaison

1. Cloud → boîtier : `{"t":"challenge","nonce":"<32 octets aléatoires, base64url>","v":1}`
2. Boîtier → cloud : `{"t":"auth","sig":"<signature>"}`
   - texte signé : `teshome-hub-v1|<SERIE>|<nonce>` (UTF-8), ECDSA P-256 avec SHA-256 ;
   - signature en base64 ou base64url, au format DER (sortie de `mbedtls_pk_sign`) ou brut r‖s (64 octets).
3. Cloud → boîtier : `{"t":"welcome"}`. Tout autre message avant cette étape, une signature fausse,
   ou plus de 10 s sans réponse ferment la liaison (code 4001).
4. Boîtier → cloud : `{"t":"hello","v":1,"fw":"0.1.0","rules_version":<version en mémoire>}`.
   Si la version diffère, le cloud envoie les règles.

Une nouvelle liaison authentifiée remplace l'ancienne (code 4000). Le nonce change à chaque connexion :
une signature enregistrée ne peut pas être rejouée. Le boîtier vérifie le certificat TLS du serveur
(magasin de certificats racine de l'ESP-IDF) : pas de connexion en clair, pas de certificat accepté sans vérification.

## Messages du boîtier

| Message | Quand | Contenu |
| --- | --- | --- |
| `tel` | toutes les 5 à 10 s | `valid`, `soc` (% utilisé par les règles), `soc_src` (`inverter` ou `voltage`), `battery_v` (V, mesurée par le boîtier, entrée 10 à 60 V), `grid` (bool), `pv_w`, `load_w`, `battery_w` (W, + charge / − décharge) |
| `devices` | au démarrage et après un appairage | `list`: `[{id, kind: "zigbee"\|"tuya_wifi", model, on, reachable}]` |
| `state` | un appareil change d'état | `id`, `on`, `by`: `rule` \| `manual` \| `local` |
| `ack` | réponse à `cmd`, `permit_join` ou `vbat_cal` | `id`, `ok`, `err` |
| `rules_applied` | règles reçues et chargées | `version` |
| `notify` | une règle du client demande de prévenir | `rule`, `message` |
| `ping` | toutes les 30 s sans autre message | le cloud répond `pong` |

Le cloud détecte lui-même la coupure et le retour du réseau (changement de `grid`), la batterie faible
(passage sous le seuil d'alerte) et le boîtier hors ligne (plus de liaison pendant 2 min).

## Messages du cloud

| Message | Contenu | Le boîtier répond |
| --- | --- | --- |
| `cmd` | `id`, `device`, `on`, `hold_s` : commande manuelle, respectée par les règles pendant `hold_s` secondes | `ack` |
| `rules` | `version`, `body` (règle standard + règles du client, voir `cloud/src/lib/rules.ts`), `devices` : `[{id, priority, surplus}]` | `rules_applied` |
| `permit_join` | `id`, `seconds` : ouvre l'appairage Zigbee | `ack` |
| `vbat_cal` | `id`, `mv` : tension de la batterie lue au multimètre ; le boîtier appelle `vbat_calibrate(mv)` | `ack` ; en cas de refus `err` = `vbat_no_measure` (`ESP_ERR_INVALID_STATE`) ou `vbat_out_of_range` (`ESP_ERR_INVALID_ARG` : plus de 5 % d'écart, ou hors 5 à 70 V) |
| `pong` | | |
| `error` | `code` : message refusé | |

Le boîtier garde les règles en flash : elles continuent de tourner sans internet.

## Correspondance avec le firmware

`body.standard` reprend `rules_config_t` (`firmware/components/rules/include/rules.h`) :
`shed_soc["1".."4"]` → `shed_soc[1..4]`, `hysteresis`, `restore_stagger_s` × 1000 → `restore_stagger_ms`,
`surplus_soc`, `surplus_w`, `soc_source` (`auto`/`inverter`/`voltage` → `SOC_SOURCE_*`),
`voltage_curve[{v, soc}]` (V × 1000 → `vcurve[{mv, soc}]`, 2 à 12 points). La tension mesurée arrive dans
`rules_energy_t.battery_mv` (`vbat_latest_mv()`), le pourcentage du convertisseur dans `soc` (`soc_unknown`
si le profil Felicity n'a pas de registre SOC). Les règles du client (`body.custom`, QUAND + SI + ALORS) demandent un moteur
complémentaire dans le firmware : à faire dans le composant `cloud_link` (étape suivante).
