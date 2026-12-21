# TES-HOME Hub rail DIN 4 modules : les deux cartes KiCad (rév. 0.4, boîtier LK-DR03)

Les deux cartes du boîtier du commerce LK-DR03 (88 × 72 × 59 mm, [../boitier-lk-dr03/](../boitier-lk-dr03/)) sont
dessinées, placées, routées et contrôlées dans KiCad 7. Les fichiers de fabrication pour JLCPCB sont prêts.
Le schéma ne change pas (rév. 0.3) ; seules les cartes passent en rév. 0.4.

## Ce qui change de la rév. 0.3 à la rév. 0.4

| | Rév. 0.3 | Rév. 0.4 | Pourquoi |
| --- | --- | --- | --- |
| Carte A | 65 × 84 mm | 65 × 82 mm | L'intérieur du LK-DR03 fait 83,5 mm de long. Tout ce qui était au-dessus de y = 50 mm descend de 2 mm, zone 230 V comprise (même fossé de 7,9 mm) |
| Carte B | 65 × 40 mm | 65 × 38 mm | Ce qui dépasse le toit du deuxième gradin doit tenir dans le nez de la façade (39 mm à l'intérieur). Les deux modules ESP32 descendent de 2 mm |
| Bornier 230 V J8 | MSTBA 2,5/2-G-5,08 (environ 15 mm avec la fiche) | MC 1,5/2-G-5,08, 320 V (environ 12 mm avec la fiche) | Doit passer sous le toit du premier gradin |
| Voyants D6, D13 | y = 12 mm sur la carte B | y = 10 mm | Place pour le module ESP32-S3 descendu |
| USB-C J5, bouton reset SW2 | x = 8,5 ; (47, 6,5) | x = 9,8 ; (48, 5) | Place pour le trou H1 de la carte B |
| Trous | H5 (2,5 ; 33), H7 (30,3 ; 56,5) sur A ; H1 (2,5 ; 11) sur B | H5 (2,4 ; 31), H7 (30,3 ; 54,5) ; H1 (2,4 ; 9) | Suivent les composants déplacés ; les entretoises restent alignées |
| Fixation de la carte A | Colonnettes du boîtier | 4 entretoises nylon M2 de 6 mm, vis par l'arrière du fond (trous percés, feuille 5 des plans du boîtier) | Position inconnue des colonnettes, et 1 mm de plus sous le toit pour la prise RJ45 |

Le contrôle d'encombrement dans le boîtier est décrit dans [../boitier-lk-dr03/README.md](../boitier-lk-dr03/README.md).

**Rien n'est fabriqué et aucun électronicien n'a relu ces cartes.** La carte A porte du 230 V : elle doit être
relue par une personne qualifiée avant toute commande et avant tout branchement au secteur.

| Fichier | Contenu |
| --- | --- |
| [carte-a.kicad_pcb](carte-a.kicad_pcb) | Carte A « alimentation et liaisons », 65 × 82 mm, 4 couches |
| [carte-b.kicad_pcb](carte-b.kicad_pcb) | Carte B « processeur, radio et façade », 65 × 38 mm, 4 couches |
| [carte-a-dessus.png](carte-a-dessus.png), [carte-a-dessous.png](carte-a-dessous.png) | Carte A, cuivre et marquage, dessus et dessous (le dessous est vu en miroir, comme si on retournait la carte) |
| [carte-b-dessus.png](carte-b-dessus.png), [carte-b-dessous.png](carte-b-dessous.png) | Carte B, idem |
| [fabrication/carte-a/](fabrication/carte-a/), [fabrication/carte-b/](fabrication/carte-b/) | Par carte : Gerber et perçages en ZIP, nomenclature (`-bom-jlcpcb.csv`), positions (`-cpl-jlcpcb.csv`) |
| `carte-a-drc.txt`, `carte-b-drc.txt` | Rapport complet du contrôle des règles de dessin |
| `carte-a.kicad_dru` | Règles d'isolement propres à la zone 230 V |
| `implantation.json` | Contour réel et position de chaque composant, lu par le modèle 3D du boîtier |
| `routage/` | Fichiers d'échange avec Freerouting (`.dsn` envoyé, `.ses` reçu) |

Comment commander : [docs/commande-jlcpcb.md](../../docs/commande-jlcpcb.md).

![Carte A, dessus](carte-a-dessus.png)

![Carte B, dessus](carte-b-dessus.png)

## Les deux cartes en chiffres

| | Carte A | Carte B |
| --- | --- | --- |
| Rôle | Entrée batterie 10-60 V, convertisseurs 5 V et 3,3 V, Ethernet, RS485 isolé, RS232, CAN isolé, shunt, mesure de tension, horloge, buzzer, détection du secteur 230 V | ESP32-S3, ESP32-H2, voyant ÉTAT, voyant SECTEUR, deux boutons, USB-C |
| Taille | 65 × 82 mm, 1,6 mm | 65 × 38 mm, 1,6 mm |
| Composants | 115 (106 en surface, 7 traversants, 2 cavaliers à souder), tous sur le dessus | 29, tous sur le dessus sauf le connecteur de nappe J10, dessous |
| Réseaux | 87 | 44 |
| Routage | 1 638 segments, 264 vias | 541 segments, 88 vias |
| Fixation | 4 vis M2 sur entretoises nylon de 6 mm vissées par l'arrière du fond (H1 à H4), 3 entretoises de 30 mm vers la carte B (H5 à H7) | 2 trous (H1, H2) et 1 trou simple pour l'entretoise nylon du milieu |

Liaison entre les cartes : nappe FFC 30 voies au pas de 0,5 mm, contacts du même côté aux deux bouts (type A),
pliée en C. J9 est sur le dessus de la carte A, J10 sous la carte B, les deux ouverts vers le bas du boîtier.

Empilement des 4 couches, sur les deux cartes : dessus (signaux et plan de masse rempli), couche 2 = masse,
couche 3 = +3,3 V, dessous (signaux et plan de masse rempli).

## Borniers (bord bas de la carte A, de gauche à droite)

| Connecteur | Bornes |
| --- | --- |
| J2, prise RJ45 | Réseau local |
| J1, fiche 2 bornes au pas de 3,5 mm | Batterie + et − (10 à 60 V) |
| J3, fiche 10 bornes au pas de 3,5 mm | A, B (RS485), TX, RX, G (RS232), H, L, G (CAN), S+, S− (shunt) |

En haut à droite, seul : J8, fiche 2 bornes au pas de 5,08 mm (Phoenix MC 1,5/2-G-5,08, 320 V, fiche MC 1,5/2-ST-5,08), N à gauche et L à droite, 230 V~.

Le premier dessin du boîtier montrait trois borniers séparés pour les liaisons, le CAN et le shunt. Ils sont
devenus une seule fiche de 10 bornes : trois embases avec leurs flancs ne tiennent pas sur 65 mm à côté de la
prise RJ45 et de la fiche batterie. Les noms des bornes sont imprimés sur la carte.

## Isolements

- **RS485** (U6, ADM2587E) et **CAN** (U12, ISOW1044) : chaque côté « bus » est un îlot séparé sur les quatre
  couches, avec sa propre masse (`GND_ISO`, `GND_CAN`), entouré d'une bande sans aucun cuivre d'environ 1 mm sur
  les côtés et de 1,2 mm sous le circuit.
- **Zone 230 V** : coin haut droit de la carte A (x ≥ 41 mm, y ≥ 60 mm). Autour, une bande de 7,9 mm sans
  cuivre sur les quatre couches. L'optocoupleur U13 est à cheval sur la bande, avec une fente fraisée de
  1,5 × 8 mm entre ses deux rangées de pattes. Les pistes de cette zone sont tracées par le script (1 mm de
  large), pas par le routeur automatique.
- Deux règles ajoutées au contrôle (`carte-a.kicad_dru`) : phase et neutre à 2,5 mm au moins l'un de l'autre ;
  tout réseau du secteur à 7,9 mm au moins de tout autre réseau. J'ai vérifié que KiCad applique bien ces deux
  règles : avec des valeurs volontairement trop grandes, le contrôle signale des erreurs ; avec les vraies
  valeurs, aucune.

## Résultat du contrôle (DRC de KiCad 7)

| | Carte A | Carte B |
| --- | --- | --- |
| Liaisons non routées | **1 (SECTEUR_IN, à tracer à la main)** | 0 |
| Erreurs d'isolement, de trou, de bord | 0 | 0 |
| Contours de composants qui se chevauchent | 1 (J1 et J2) | 0 |
| Marquage qui se chevauche, touche du cuivre nu ou le bord | 15 | 6 |

Ce qui reste, et pourquoi c'est accepté pour un prototype :

- **SECTEUR_IN, carte A : une liaison à tracer à la main avant la commande.** Elle va de la via SECTEUR_IN en
  (29,7 ; 25,4) à la pastille 27 de J9 en (38,25 ; 32,65), coordonnées KiCad. Freerouting et le petit routeur
  `completer.py` (qui finit les liaisons laissées par Freerouting) n'ont pas trouvé de place : la sortie de J9 est
  très serrée. Dans KiCad, tracer en piste de 0,15 mm, éventuellement en déplaçant une piste voisine.
  Les Gerbers de la carte A sont à refaire après (`carte_din.py fabrication`).
- CAN_RX passe en piste de 0,15 mm et fait un long détour : sans effet à la vitesse du bus CAN (1 Mbit/s au plus).

- J1 et J2 : les zones de garde des deux connecteurs se recouvrent, pas les connecteurs. Il reste environ
  1,1 mm entre le corps de la prise RJ45 et celui de la fiche batterie.
- Marquage : textes de référence serrés ou coupés au bord par les connecteurs. Le fabricant retire en général
  le marquage sur le cuivre nu. Sans effet électrique.

Le contrôle ne dit pas que la carte fonctionne. Il dit que le dessin respecte les distances et que tout ce
que le schéma relie est relié.

## Ce qui n'est pas vérifié

À faire relire avant la commande :

1. **Zone 230 V** : distances dans l'air et en surface selon la norme visée, tenue de la résistance fusible
   F4 et des résistances R39, R40, R42, essai d'isolement à 3 kV entre le bornier secteur et la basse tension.
2. **Brochages repris sans fiche technique relue** : LED à trois couleurs D6 et D13 (ordre des pattes),
   sens de la pile BT1, empreinte de l'ESP32-H2-MINI-1 (dessinée à partir de celle du C6-MINI-1).
3. **Prise USB-C J5** : l'empreinte est celle de la GCT USB4115-03-C. Sa hauteur doit atteindre la façade ;
   si elle est trop courte, il faut le modèle plus haut de la même famille (à vérifier sur la fiche).
4. **Sens de la nappe** entre J9 et J10 : le brochage de J10 suppose une nappe à contacts du même côté,
   pliée en C. À vérifier avec la nappe réelle avant de mettre sous tension.
5. **Bilan de puissance serré** : environ 0,85 A sur le 5 V pour 1 A disponible, et jusqu'à 0,93 A en pointe
   sur le 3,3 V pour 1 A.
6. **Routage automatique** : aucune paire différentielle ni longueur n'a été réglée à la main (USB, Ethernet
   entre le W5500 et la prise). Suffisant en général pour un prototype à 10/100 Mbit/s et en USB 2.0 pleine
   vitesse, à confirmer par la relecture.
7. **Dimensions intérieures du boîtier LK-DR03** : cotes du plan du vendeur, en partie relevées à la règle. À mesurer sur un échantillon (voir [../boitier-lk-dr03/README.md](../boitier-lk-dr03/README.md)).
8. **Références LCSC** : seules celles déjà relevées pour l'ancienne carte sont dans la nomenclature. Les
   pièces nouvelles (ISOW1044, INA228, ADS1115, LTV-814S, borniers, nappe, varistance, etc.) sont à chercher
   et leur stock à vérifier au moment de la commande.

## Refaire les fichiers

Avec le Python du système, celui qui contient le module `pcbnew` de KiCad 7 :

    /usr/bin/python3 hardware/scripts/carte_din.py placer         # place les composants, écrit les deux cartes
    /usr/bin/python3 hardware/scripts/carte_din.py dsn            # fichiers pour Freerouting
    cd hardware/kicad-din/routage                                # Freerouting 1.8.0 (les versions 1.9 et 2.0
    xvfb-run java -jar freerouting-1.8.0.jar -de $PWD/carte-a.dsn -do $PWD/carte-a.ses -mp 100   # ne posent pas
    xvfb-run java -jar freerouting-1.8.0.jar -de $PWD/carte-b.dsn -do $PWD/carte-b.ses -mp 30    # les vias des plans)
    cd -
    /usr/bin/python3 hardware/scripts/carte_din.py finir          # importe le routage, pistes 230 V, plans, DRC
    /usr/bin/python3 hardware/scripts/carte_din.py fabrication    # Gerber, perçages, nomenclature, positions
    /usr/bin/python3 hardware/scripts/carte_din.py implantation   # placement réel pour le modèle 3D

`placer`, `dsn` et `finir` acceptent `a` ou `b` à la suite pour ne traiter qu'une carte. `placer` refuse de
continuer si un composant n'a pas les mêmes réseaux que dans le schéma (`schema.py`).
