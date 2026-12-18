# Matériel TES-HOME Hub

Révision 0.1 : schéma de conception et boîtier imprimable. Rien n'est encore fabriqué.

| Fichier | Contenu |
| --- | --- |
| [schema/teshome-hub-rev0.1.pdf](schema/teshome-hub-rev0.1.pdf) | Schéma électrique, 5 feuilles (alimentation, ESP32-S3 + H2, Ethernet, liaisons Felicity, interface) |
| [schema/netlist.csv](schema/netlist.csv) | Liste des 83 réseaux et de leurs points |
| [boitier/boitier-base.stl](boitier/boitier-base.stl), [boitier-couvercle.stl](boitier/boitier-couvercle.stl) | Boîtier à imprimer en 3D |
| `boitier/*.step` | Mêmes pièces + carte et assemblage, pour un logiciel de CAO ou un fabricant |
| `boitier/rendu-*.png` | Vues 3D : ouvert, fermé, éclaté, arrière |
| `scripts/schema.py`, `scripts/boitier.py`, `scripts/rendus.sh` | Régénèrent tout depuis le code |

![Vue éclatée](boitier/rendu-eclate.png)

## La carte en bref

- Carte 100 × 70 mm, coins découpés, 4 trous de fixation M3.
- Entrée 12–60 V DC sur bornier, alimentée par la batterie du convertisseur : le boîtier reste allumé
  pendant la coupure. Protection : fusible réarmable, TVS 64 V, anti-inversion.
- ESP32-S3-WROOM-1 (WiFi, Bluetooth, règles) + ESP32-H2-MINI-1 (Zigbee), comme la carte de référence
  Espressif. Les deux modules ont l'antenne au bord de la carte.
- 3 prises RJ45 en façade : LAN (Ethernet W5500), FELICITY 485 (RS485 isolé), FELICITY 232.
- USB-C sur le côté pour l'atelier, horloge sauvegardée par pile, bouton d'appairage, voyant RGB, buzzer.

## Le boîtier en bref

- 109 × 79 × 31 mm, deux pièces : fond avec parois et couvercle vissé (4 vis M3 × 10 dans inserts laiton).
- Façade : 3 RJ45 et le bornier d'alimentation. Côté droit : USB-C. Aérations sur les côtés et au-dessus
  de l'alimentation.
- Couvercle : bouton d'appairage (poussoir imprimé), voyant (conduit de lumière 3 mm), trou de reset.
- Fond : 2 trous en trou de serrure pour le mur, 2 taraudages M4 pour une pince rail DIN 35 mm du commerce.
- Impression : PETG ou ASA (tient la chaleur d'un local technique), 0,2 mm, 3 parois. Pas de PLA, qui se
  déforme vers 55 °C. Pas de peinture métallisée : elle bloquerait les antennes.

## Du prototype au produit fini

| # | Étape | Qui | Résultat |
| --- | --- | --- | --- |
| 1 | Valider le principe sur le kit Espressif + module RS485 (`docs/materiel-prototype.md`) | TES-HOME + Claude | Lecture d'un vrai Felicity, une prise Zigbee pilotée |
| 2 | Relever le brochage RJ45 et les registres Modbus de chaque modèle Felicity vendu | TES-HOME | Profils dans `firmware/profiles/` |
| 3 | Saisir ce schéma dans KiCad, choisir les références exactes disponibles chez l'assembleur (LCSC, JLCPCB), contrôle ERC | Claude ou électronicien | Projet KiCad |
| 4 | Router la carte (4 couches conseillées), zones d'antenne dégagées, isolation 2,5 kV du RS485, DRC | Électronicien | Fichiers Gerber + liste de placement |
| 5 | Relecture du schéma et du routage par un électronicien | Électronicien | Corrections |
| 6 | Fabriquer 5 à 10 cartes assemblées (JLCPCB ou PCBWay), imprimer les boîtiers | TES-HOME | Prototypes |
| 7 | Tests : 12 à 60 V, inversion, surtension, chaleur 45 °C, 72 h sans arrêt, portée Zigbee dans une maison en béton, chaque modèle Felicity | TES-HOME + Claude | Rapport de tests |
| 8 | Pilote chez 3 à 5 clients pendant un mois | TES-HOME | Retours terrain, rév. 0.2 |
| 9 | Conformité : marquage CE (directive radio RED 2014/53/UE, CEM, RoHS) si vente en Europe ; homologation des équipements radio auprès de l'ARCEP Togo pour le Togo. Les modules Espressif déjà certifiés réduisent les essais. À confirmer avec un laboratoire | TES-HOME + laboratoire | Certificats |
| 10 | Série : boîtier injecté (moule) ou boîtier standard du commerce découpé, banc de programmation et de test, identité unique et Secure Boot par boîtier, étiquette QR, notice | TES-HOME + fabricant | Produit vendable |

La directive basse tension (LVD) ne s'applique qu'à partir de 75 V DC : avec une entrée limitée à 60 V,
le boîtier n'y est pas soumis, mais le bornier reste relié à une batterie qui peut débiter très fort,
d'où le fusible.
