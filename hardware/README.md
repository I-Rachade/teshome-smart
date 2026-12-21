# Matériel TES-HOME Hub

Deux versions. La cible actuelle est la version **rail DIN 4 modules** dans le boîtier du commerce **LK-DR03**
(88 × 72 × 59 mm) : schéma rév. 0.3, deux cartes rév. 0.4 routées dans [kicad-din/](kicad-din/), boîtier et
contrôle d'encombrement dans [boitier-lk-dr03/](boitier-lk-dr03/). La première version « de
bureau » (rév. 0.1, une carte de 100 × 70 mm et un boîtier à imprimer) est gardée plus bas pour mémoire.
Rien n'est encore fabriqué : les cartes doivent être relues par un électronicien avant la commande.

| Fichier | Contenu |
| --- | --- |
| [schema/teshome-hub-rev0.3.pdf](schema/teshome-hub-rev0.3.pdf) | Schéma électrique rév. 0.3, 7 feuilles (alimentation et mesure batterie, ESP32-S3 + H2, Ethernet, liaisons Felicity, interface et voyant secteur, shunt, CAN et détection du secteur 230 V, nappe entre les deux cartes). Base de la version rail DIN |
| [kicad-din/](kicad-din/) | Version rail DIN : les deux cartes KiCad rév. 0.4 (65 × 82 et 65 × 38 mm) routées et contrôlées, leurs vues, et les fichiers de fabrication JLCPCB (Gerber, perçages, nomenclature, positions) |
| [boitier-lk-dr03/](boitier-lk-dr03/) | Boîtier LK-DR03 : plans des découpes pour le vendeur (rév. B, 5 feuilles), contrôle des cartes dans le boîtier (coupe, vue du fond, cotes de montage) |
| [hutschiene-4m/](hutschiene-4m/) | Boîtier rail DIN 4 modules supposé de 71 × 90 × 58 mm, pour les cartes rév. 0.3 : découpes, aperçus légendés, rendus, et le boîtier à imprimer en 3D. Gardé pour mémoire, pas encore refait pour les cartes rév. 0.4 |
| [hutschiene-3m/](hutschiene-3m/) | Concept rail DIN 3 modules précédent, sans la détection du secteur. Gardé pour mémoire |
| [schema/teshome-hub-rev0.1.pdf](schema/teshome-hub-rev0.1.pdf) | Schéma rév. 0.1, celui de la carte de bureau routée ci-dessous |
| [schema/netlist.csv](schema/netlist.csv) | Liste des 109 réseaux et de leurs points (rév. 0.3) |
| [kicad/teshome-hub.kicad_pcb](kicad/teshome-hub.kicad_pcb) | Carte KiCad 7 : 107 composants, 4 couches, routée (1 204 segments, 224 vias), plans de masse, zones d'antenne et d'isolation |
| [kicad/routage-dessus.png](kicad/routage-dessus.png), [kicad/routage-dessous.png](kicad/routage-dessous.png) | Vues du routage, dessus et dessous (miroir) |
| [kicad/fabrication/](kicad/fabrication/) | Gerber + perçages en ZIP, BOM et positions : prêts pour JLCPCB (premier lot de 5, sans relecture externe) |
| `kicad/routage/` | Fichiers d'échange avec Freerouting (.dsn envoyé, .ses reçu) |
| [kicad/placement-dessus.png](kicad/placement-dessus.png) | Vue du placement, face composants |
| [kicad/bom-jlcpcb.csv](kicad/bom-jlcpcb.csv), [kicad/cpl-jlcpcb.csv](kicad/cpl-jlcpcb.csv) | Nomenclature et positions au format JLCPCB (références LCSC à compléter) |
| [boitier/boitier-base.stl](boitier/boitier-base.stl), [boitier-couvercle.stl](boitier/boitier-couvercle.stl) | Boîtier à imprimer en 3D |
| `boitier/*.step` | Mêmes pièces + carte et assemblage, pour un logiciel de CAO ou un fabricant |
| `boitier/rendu-*.png` | Vues 3D : ouvert, fermé, éclaté, arrière |
| `scripts/schema.py`, `scripts/carte_din.py` (cartes rail DIN), `scripts/hutschiene4m.py` (boîtier rail DIN), `scripts/carte.py`, `scripts/import_ses.py`, `scripts/fabrication.py`, `scripts/boitier.py`, `scripts/rendus.sh` | Régénèrent tout depuis le code (`carte.py` se lance avec le Python système qui contient le module `pcbnew` de KiCad 7) |

![Vue éclatée](boitier/rendu-eclate.png)

## La carte en bref

- Carte 100 × 70 mm, coins découpés, 4 trous de fixation M3.
- Entrée 10–60 V DC sur bornier, alimentée par la batterie du convertisseur : le boîtier reste allumé
  pendant la coupure. Protection : fusible réarmable, TVS 64 V, anti-inversion.
- ESP32-S3-WROOM-1 (WiFi, Bluetooth, règles) + ESP32-H2-MINI-1 (Zigbee), comme la carte de référence
  Espressif. Les deux modules ont l'antenne au bord de la carte.
- 3 prises RJ45 en façade : LAN (Ethernet W5500), FELICITY 485 (RS485 isolé), FELICITY 232.
- USB-C sur le côté pour l'atelier, horloge sauvegardée par pile, bouton d'appairage, voyant RGB, buzzer.

## Entrée batterie et mesure de la tension (rév. 0.3)

Le boîtier est alimenté par la batterie et mesure sa tension sur sa propre borne. Cette mesure sert à
calculer un pourcentage de charge quand le convertisseur ne le donne pas, et de secours quand la liaison
avec le convertisseur tombe.

| Point | Rév. 0.1 | Rév. 0.3 |
| --- | --- | --- |
| Plage d'entrée | Annoncée 12–60 V | 10–60 V : démarrage à 9 V, tenue continue 64 V (pièces 100 V derrière la TVS) |
| + et − inversés | Q1 bloque, mais la TVS D1 conduisait et faisait déclencher le fusible | D1 bidirectionnelle : aucun courant, le boîtier reste éteint sans dégât |
| Mesure de tension | Pont à 1 % après le fusible, ADC de l'ESP32 : environ ±3 % (±1,5 V à 52 V) | Pont à 0,1 % pris sur la borne, ADC 16 bits ADS1115 : ±0,3 % (±0,15 V à 52 V), 3 mV de résolution |
| Étalonnage | Aucun | Un point, au multimètre, depuis l'app ; gardé en mémoire |
| Secours | Aucun | L'ADC de l'ESP32 reste câblé si l'ADS1115 ne répond pas |

Câblage conseillé : deux fils fins (0,5 à 1 mm²) directement sur les bornes de la batterie, avec un fusible
de 1 A côté batterie. Pris au loin sur un câble de puissance, le boîtier mesurerait la chute de tension du
câble en plus.

Limite à connaître : la tension ne donne qu'une estimation du pourcentage. Elle baisse quand un gros
appareil tire du courant et monte pendant la charge, et sur une batterie lithium LiFePO4 elle ne bouge
presque pas entre 20 % et 90 %. Le programme lisse donc la mesure, et le pourcentage du convertisseur
reste prioritaire quand il est disponible.

Programme : `firmware/components/vbat` (lecture, lissage, étalonnage), testé par
`firmware/test/host/test_vbat.c`. Les pièces nouvelles (U10, D9, C28) seront placées sur les cartes de la
version rail DIN ; la carte de bureau routée reste en rév. 0.1.

## Pourcentage de la batterie : trois sources (rév. 0.3)

| Source | Quand | Précision | Matériel |
| --- | --- | --- | --- |
| Convertisseur Felicity (RS485, RS232) | Dès qu'il communique | Celle du convertisseur | Déjà là |
| BMS de la batterie lithium, par le bus CAN | Batterie lithium avec prise CAN | Celle du BMS, la meilleure | U12 ISOW1044 (CAN isolé), bornier 3 points H / L / G |
| Compteur de courant sur shunt | Toute batterie, y compris au plomb, sans aucune communication | 1 à 2 %, recalé à chaque charge complète | U11 INA228, bornier 2 points S+ / S−, shunt 50 ou 75 mV sur le câble négatif |
| Tension de la batterie | Toujours disponible, dernier secours et recalage | Estimation | U10 ADS1115 |

Le port CAN écoute le câble qui relie la batterie au convertisseur, sans y parler par défaut. Le shunt se
pose sur le câble négatif de la batterie ; l'INA228 additionne le courant en continu. Sur le boîtier rail
DIN 4 modules, ces deux borniers sont en bas avec toute la basse tension.

Reste à faire : le programme (lecture INA228 et compteur d'ampères-heures, écoute CAN), et le choix
définitif de la puce CAN selon le stock du fabricant.

## Présence du secteur public (rév. 0.3)

Le boîtier sait de deux façons si le courant du secteur public est là :

1. Par le convertisseur, quand il communique : il donne la tension de son entrée secteur.
2. Par sa propre entrée 230 V, bornier L / N sur la face du haut : deux fils fins pris sur l'arrivée du
   secteur, avant le convertisseur, derrière un petit disjoncteur ou un porte-fusible. Elle marche avec
   n'importe quel convertisseur, même muet.

Circuit de l'entrée 230 V (feuille 6) : résistance fusible 10 Ω, varistance 275 V~, trois résistances
68 kΩ en série, optocoupleur à entrée alternative LTV-814S. Le courant est d'environ 1,1 mA et la
dissipation de 0,26 W. Le programme déclare la coupure après 40 ms sans impulsion, et la présence à
partir d'environ 90 V. Le voyant SECTEUR de la façade (D13, deux couleurs) est vert quand le secteur est
là, rouge pendant la coupure, éteint tant que l'état est inconnu.

Sécurité : la zone 230 V de la carte A est seule sur la face du haut, à 7,9 mm au moins de tout autre
cuivre sur les quatre couches, avec une fente fraisée sous l'optocoupleur. Elle doit être validée par un électronicien
(distances, essai d'isolement à 3 kV) avant tout branchement au secteur. Rien n'est encore fabriqué ni
essayé.

Programme : `firmware/components/secteur` (lecture de l'entrée sur IO36, voyant, choix entre l'entrée
230 V et l'information du convertisseur), testé par `firmware/test/host/test_secteur.c`.

## La carte KiCad de la version de bureau, rév. 0.1 (état au 18/12/2026)

Cette partie décrit l'ancienne carte de 100 × 70 mm. Les cartes de la version rail DIN sont décrites dans
[kicad-din/README.md](kicad-din/README.md).

Chaîne de fabrication de la carte :
1. `carte.py` crée la carte placée (sans pistes) depuis `schema.py`.
2. Export Specctra (.dsn) depuis KiCad, couches internes déclarées « power » pour que le routeur ne coupe pas
   les plans masse et 3,3 V, puis Freerouting (`-mp 40`).
3. `import_ses.py` réimporte les pistes et vias dans la carte ; remplir les zones (touche B dans KiCad).

Contrôle DRC après routage et retouches : aucune erreur électrique (toutes les liaisons faites, aucun
écart d'isolement). Restent des avertissements de sérigraphie (textes qui se chevauchent ou mordent les
pastilles), que JLCPCB rogne automatiquement. `fabrication.py` produit Gerber, BOM et positions.
Guide de commande : [docs/commande-jlcpcb.md](../docs/commande-jlcpcb.md).

Points à faire vérifier par l'électronicien :
- brochages pris sans fiche définitive : RJ45 HR911105A (LED, points milieux), ESP32-H2-MINI-1 (empreinte
  reprise de l'ESP32-C6-MINI-1, même famille), bornier, LED RGB, RJ45 « FELICITY 232 » ;
- largeur des pistes de puissance 12–60 V (le routeur a mis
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
| 7 | Tests : 10 à 60 V, inversion, surtension, chaleur 45 °C, 72 h sans arrêt, portée Zigbee dans une maison en béton, chaque modèle Felicity | TES-HOME + Claude | Rapport de tests |
| 8 | Pilote chez 3 à 5 clients pendant un mois | TES-HOME | Retours terrain, rév. 0.2 |
| 9 | Conformité : marquage CE (directive radio RED 2014/53/UE, CEM, RoHS) si vente en Europe ; homologation des équipements radio auprès de l'ARCEP Togo pour le Togo. Les modules Espressif déjà certifiés réduisent les essais. À confirmer avec un laboratoire | TES-HOME + laboratoire | Certificats |
| 10 | Série : boîtier injecté (moule) ou boîtier standard du commerce découpé, banc de programmation et de test, identité unique et Secure Boot par boîtier, étiquette QR, notice | TES-HOME + fabricant | Produit vendable |

La directive basse tension (LVD) ne s'applique qu'à partir de 75 V DC ou 50 V AC. La version de bureau,
limitée à 60 V DC, n'y est pas soumise. La version rail DIN a une entrée 230 V~ pour détecter le secteur :
elle entre donc très probablement dans le champ de cette directive, ce qui ajoute des essais de sécurité
électrique. À confirmer avec le laboratoire. Dans les deux cas, le bornier batterie reste relié à une
batterie qui peut débiter très fort, d'où le fusible.
