# TES-HOME SMART

Boîtier et application pour utiliser au mieux l'énergie pendant une coupure de courant : le boîtier lit
le convertisseur Felicity (batterie, réseau, PV), puis allume ou éteint les appareils Tuya (Zigbee et WiFi)
selon des règles que le client choisit. Les règles tournent dans le boîtier : tout marche sans internet.

Cahier des charges et architecture : document « TES-HOME SMART : cahier des charges et architecture »
dans le projet Claude TES-HOME SMART.

## Contenu

| Dossier | Contenu | État |
| --- | --- | --- |
| `firmware/` | Firmware du boîtier (ESP-IDF, ESP32-S3 + ESP32-H2) | Étape 2, en cours |
| `firmware/components/rules` | Moteur de règles et règle standard TES-HOME (C pur) | Fait, testé |
| `firmware/components/felicity` | Trame Modbus RTU, décodage par profil, lecture UART | Fait, testé sur ordinateur ; à tester sur un convertisseur |
| `firmware/components/zigbee_gw` | Passerelle Zigbee (coordinateur sur l'ESP32-H2) | À faire : pour l'instant journalise les commandes |
| `firmware/profiles` | Profils par famille de convertisseurs Felicity | Format prêt, registres à relever |
| `hardware/` | Schéma électrique, boîtier 3D, feuille de route jusqu'au produit | Rév. 0.1, à faire relire |
| `docs/materiel-prototype.md` | Liste du matériel et câblage du kit | Prêt |
| `cloud/` | API Cloudflare Workers + D1, liaison sécurisée des boîtiers (Durable Objects) | Étape 3, fait, testé ; pas encore déployé |
| `app/` | Site web Next.js (tableau de bord, éditeur de règles, réglages), base des apps Android/iPhone | Étape 3, fait |
| `docs/protocole-cloud.md` | Protocole boîtier ↔ cloud (identité ECDSA, messages) | Prêt ; côté firmware à faire |

## Règle standard (modifiable par le client)

| Priorité | Exemples | Coupé sans réseau quand la batterie passe sous |
| --- | --- | --- |
| 1 Essentiel | Frigo, lumières, routeur | Jamais |
| 2 Confort | Ventilateurs, TV | 30 % |
| 3 Gros consommateurs | Chauffe-eau, pompe | 60 % |
| 4 Climatisation | Climatiseurs | Dès la coupure |

Un appareil coupé revient 10 points au-dessus de son seuil. Au retour du réseau, un appareil est
rallumé toutes les 30 s. Une commande manuelle du client est toujours respectée.

## Tester sur un ordinateur

```bash
make -C firmware/test/host test
```

Cloud et site web (détails dans `cloud/README.md`) :

```bash
cd app && npm ci && npm run build
cd ../cloud && npm ci && npm run typecheck && npm test
```

## Compiler pour le boîtier

ESP-IDF 5.4 ou plus récent :

```bash
cd firmware
idf.py set-target esp32s3
idf.py build flash monitor
```

## Sécurité

- Aucun secret dans Git (Gitleaks bloque la PR). Les clés de signature du firmware restent hors du dépôt.
- Secure Boot v2 et chiffrement de la flash pour les boîtiers de série (définitif, pas sur le kit).
- Contrôles automatiques à chaque PR et chaque jour : `.github/workflows/securite.yml` (Gitleaks, Semgrep C et TypeScript),
  `.github/workflows/cloud.yml` (tests, `npm audit`), Dependabot pour les mises à jour de sécurité.
- Cloud : voir le tableau des risques et parades dans `cloud/README.md`.
