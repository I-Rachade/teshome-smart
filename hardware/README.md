# Matériel TES-HOME Hub

Révision 0.1 : schéma de conception, carte KiCad placée et routée automatiquement (Freerouting), boîtier
imprimable. Rien n'est encore fabriqué : la carte doit être relue par un électronicien avant la commande.

| Fichier | Contenu |
| --- | --- |
| [schema/teshome-hub-rev0.1.pdf](schema/teshome-hub-rev0.1.pdf) | Schéma électrique, 5 feuilles (alimentation, ESP32-S3 + H2, Ethernet, liaisons Felicity, interface) |
| [schema/netlist.csv](schema/netlist.csv) | Liste des 87 réseaux et de leurs points |
| [kicad/teshome-hub.kicad_pcb](kicad/teshome-hub.kicad_pcb) | Carte KiCad 7 : 107 composants, 4 couches, routée (1 204 segments, 224 vias), plans de masse, zones d'antenne et d'isolation |
| [kicad/routage-dessus.png](kicad/routage-dessus.png), [kicad/routage-dessous.png](kicad/routage-dessous.png) | Vues du routage, dessus et dessous (miroir) |
| [kicad/fabrication/](kicad/fabrication/) | Gerber + perçages en ZIP, BOM et positions : **brouillon, à ne pas commander avant relecture** |
| `kicad/routage/` | Fichiers d'échange avec Freerouting (.dsn envoyé, .ses reçu) |
| [kicad/placement-dessus.png](kicad/placement-dessus.png) | Vue du placement, face composants |
| [kicad/bom-jlcpcb.csv](kicad/bom-jlcpcb.csv), [kicad/cpl-jlcpcb.csv](kicad/cpl-jlcpcb.csv) | Nomenclature et positions au format JLCPCB (références LCSC à compléter) |
| [boitier/boitier-base.stl](boitier/boitier-base.stl), [boitier-couvercle.stl](boitier/boitier-couvercle.stl) | Boîtier à imprimer en 3D |
| `boitier/*.step` | Mêmes pièces + carte et assemblage, pour un logiciel de CAO ou un fabricant |
| `boitier/rendu-*.png` | Vues 3D : ouvert, fermé, éclaté, arrière |
| `scripts/schema.py`, `scripts/carte.py`, `scripts/boitier.py`, `scripts/rendus.sh` | Régénèrent tout depuis le code (`carte.py` se lance avec le Python système qui contient le module `pcbnew` de KiCad 7) |

![Vue éclatée](boitier/rendu-eclate.png)

## La carte en bref

- Carte 100 × 70 mm, coins découpés, 4 trous de fixation M3.
- Entrée 12–60 V DC sur bornier, alimentée par la batterie du convertisseur : le boîtier reste allumé
  pendant la coupure. Protection : fusible réarmable, TVS 64 V, anti-inversion.
- ESP32-S3-WROOM-1 (WiFi, Bluetooth, règles) + ESP32-H2-MINI-1 (Zigbee), comme la carte de référence
  Espressif. Les deux modules ont l'antenne au bord de la carte.
- 3 prises RJ45 en façade : LAN (Ethernet W5500), FELICITY 485 (RS485 isolé), FELICITY 232.
- USB-C sur le côté pour l'atelier, horloge sauvegardée par pile, bouton d'appairage, voyant RGB, buzzer.

## La carte KiCad (état au 18/12/2026)

Chaîne de fabrication de la carte :
1. `carte.py` crée la carte placée (sans pistes) depuis `schema.py`.
2. Export Specctra (.dsn) depuis KiCad, couches internes déclarées « power » pour que le routeur ne coupe pas
   les plans masse et 3,3 V, puis Freerouting (`-mp 40`).
3. `import_ses.py` réimporte les pistes et vias dans la carte ; remplir les zones (touche B dans KiCad).

Contrôle DRC après routage : toutes les liaisons sont faites sauf une (un bout de piste GND_ISO près de
l'ADM2587E), aucune erreur d'isolement ni de piste trop proche. Restent à corriger à la main :
- 11 pastilles reliées au plan de masse par un seul rayon thermique (elles ont aussi une piste) ;
- 1 via GND_ISO isolée, la liaison GND_ISO manquante ;
- des textes de sérigraphie qui se chevauchent ou mordent les pastilles.

Points à faire vérifier par l'électronicien :
- brochages pris sans fiche définitive : RJ45 HR911105A (LED, points milieux), ESP32-H2-MINI-1 (empreinte
  reprise de l'ESP32-C6-MINI-1, même famille), bornier, LED RGB, RJ45 « FELICITY 232 » ;
- résistance RON du LM5164 (calculateur TI) et largeur des pistes de puissance 12–60 V (le routeur a mis
  0,25 mm partout, 2 tronçons à 0,1 mm) ;
- paires Ethernet et USB (longueurs, impédance), retour de masse sous l'alimentation à découpage ;
- distance d'isolement du RS485 (saignée sous l'ADM2587E, 2,5 kV) ;
- le cavalier de terminaison 120 Ω est sur la barrette JP2 (2 × 5) : 3 cavaliers au total.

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
| 3 | ~~Saisir ce schéma dans KiCad~~ fait (carte placée) ; choisir les références LCSC exactes | Claude ou électronicien | Projet KiCad |
| 4 | ~~Router la carte~~ fait avec Freerouting ; corriger les points ci-dessus | Électronicien | Gerber définitifs |
| 5 | Relecture du schéma et du routage par un électronicien | Électronicien | Corrections |
| 6 | Fabriquer 5 à 10 cartes assemblées (JLCPCB ou PCBWay), imprimer les boîtiers | TES-HOME | Prototypes |
| 7 | Tests : 12 à 60 V, inversion, surtension, chaleur 45 °C, 72 h sans arrêt, portée Zigbee dans une maison en béton, chaque modèle Felicity | TES-HOME + Claude | Rapport de tests |
| 8 | Pilote chez 3 à 5 clients pendant un mois | TES-HOME | Retours terrain, rév. 0.2 |
| 9 | Conformité : marquage CE (directive radio RED 2014/53/UE, CEM, RoHS) si vente en Europe ; homologation des équipements radio auprès de l'ARCEP Togo pour le Togo. Les modules Espressif déjà certifiés réduisent les essais. À confirmer avec un laboratoire | TES-HOME + laboratoire | Certificats |
| 10 | Série : boîtier injecté (moule) ou boîtier standard du commerce découpé, banc de programmation et de test, identité unique et Secure Boot par boîtier, étiquette QR, notice | TES-HOME + fabricant | Produit vendable |

La directive basse tension (LVD) ne s'applique qu'à partir de 75 V DC : avec une entrée limitée à 60 V,
le boîtier n'y est pas soumis, mais le bornier reste relié à une batterie qui peut débiter très fort,
d'où le fusible.
