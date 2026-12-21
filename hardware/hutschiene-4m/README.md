# TES-HOME Hub rév. 0.3 : rail DIN 4 modules, avec détection du secteur 230 V

> **Remplacé le 21/12/2026** : la cible est maintenant le boîtier du commerce LK-DR03, avec les cartes rév. 0.4
> (65 × 82 et 65 × 38 mm), voir [hardware/boitier-lk-dr03/](/hardware/boitier-lk-dr03/). Ce dossier décrit les cartes
> rév. 0.3 (65 × 84 et 65 × 40 mm). Ses scripts lisent `kicad-din/implantation.json`, qui décrit désormais la
> rév. 0.4 : ne pas les relancer sans les adapter.

Boîtier 71 × 90 × 58 mm (4 modules). C'est la cible actuelle. Elle reprend tout le concept 3 modules
([../hutschiene-3m/](../hutschiene-3m/)) et ajoute l'entrée 230 V qui dit si le secteur public est là, et son
voyant en façade. Le passage à 4 modules donne la place d'isoler cette entrée du reste.

Rien n'est fabriqué. Les dimensions intérieures du boîtier sont supposées : à confirmer sur un échantillon.

Le modèle suit maintenant les deux cartes routées dans KiCad ([../kicad-din/](../kicad-din/)) : la position
des connecteurs, des trous et de chaque composant est lue dans `kicad-din/implantation.json`, écrit par
`carte_din.py implantation`. Si le placement change, le boîtier et les images suivent.

| Fichier | Contenu |
| --- | --- |
| [apercu-carteA.png](apercu-carteA.png) | Carte A vue de dessus, 25 repères et leur rôle, cotes, zone 230 V |
| [apercu-carteB.png](apercu-carteB.png) | Carte B vue de dessus, 8 repères et leur rôle, cotes |
| `realiste-facade.png`, `realiste-dessus.png`, `realiste-dessous.png` | Boîtier fermé sur son rail : façade, face du haut (bornier secteur), face du bas (basse tension) |
| `realiste-ouvert.png`, `realiste-eclate.png` | Boîtier ouvert et vue éclatée |
| `boitier-din-decoupes.step/.stl`, `assemblage-din.step` | Boîtier avec ses découpes, et assemblage complet, pour la CAO ou le fabricant |
| `rendu-*.png` | Vues simples de contrôle (OpenSCAD) |

![Façade](realiste-facade.png)

## Où sont les connexions

| Face | Bornier | Fils |
| --- | --- | --- |
| Bas | LAN (RJ45) | Réseau local |
| Bas | Batterie + / − (fiche 2 bornes) | 10 à 60 V, alimente la boîte et mesure la tension |
| Bas | A / B / TX / RX / G / H / L / G / S+ / S− (fiche 10 bornes) | RS485 (A, B) et RS232 (TX, RX, G) vers le convertisseur, CAN (H, L, G) vers un BMS ou un convertisseur, shunt (S+, S−) : deux fils fins venant du shunt sur le câble négatif de la batterie |
| Haut | Secteur L / N | 230 V~ pris avant le convertisseur, pour la détection seulement |
| Façade | USB-C | Programmation et diagnostic |

Règle de câblage : toute la basse tension en bas, le 230 V seul en haut. On ne peut pas se tromper de
bornier, et les fils secteur ne croisent pas les fils de mesure. Le bornier secteur est gris, au pas de
5,08 mm ; les autres sont verts, au pas de 3,5 mm.

Les trois borniers séparés du premier dessin (liaisons, CAN, shunt) sont devenus une seule fiche de
10 bornes : sur 65 mm de large, trois embases avec leurs flancs ne tenaient pas à côté de la prise RJ45 et
du bornier batterie. La fiche batterie reste à part pour qu'on ne puisse pas la confondre.

Façade : voyant ÉTAT (trois couleurs), voyant SECTEUR (vert : secteur présent, rouge : coupure, éteint :
état inconnu), bouton APPAIRAGE, bouton RESET, USB-C.

## Les deux cartes

![Carte A](apercu-carteA.png)

![Carte B](apercu-carteB.png)

- Carte A, 65 × 84 mm, au fond du boîtier, à 9 mm du dos : alimentation, Ethernet, RS485, RS232, CAN, shunt,
  mesure de la tension, horloge, buzzer, et la zone 230 V.
- Carte B, 65 × 40 mm, derrière la façade : ESP32-S3, ESP32-H2, les deux voyants, les deux boutons, USB-C.
  Les antennes sont loin du rail métallique.
- Liaison par nappe FFC 30 voies (le concept 3 modules en annonçait 16, ce n'était pas assez pour le SPI de
  l'Ethernet, les deux liaisons série, le CAN, l'I2C, les interruptions et l'alimentation) et trois
  entretoises nylon M2.
- Le convertisseur 5 V (bobine, LM5164) et le buzzer sont en haut à gauche de la carte A, à l'opposé de la
  zone 230 V ; les liaisons isolées (RS485, CAN) et le shunt sont juste derrière la fiche 10 bornes.
- La pile de l'horloge est une CR1220 à picots, debout sur la tranche.

## La zone 230 V

- Elle occupe le coin haut droit de la carte A (24 × 24 mm) : bornier, résistance fusible, varistance, trois
  résistances 68 kΩ. L'optocoupleur est à cheval sur la limite, avec une fente fraisée dessous (1,5 × 8 mm).
- Aucun autre cuivre à moins de 7,9 mm, sur les quatre couches. La carte KiCad le contrôle par une règle. `hutschiene4m.py` le contrôle à chaque lancement, en plus
  des chevauchements et des hauteurs.
- Le courant est limité à environ 1 mA ; l'entrée ne sert qu'à détecter, elle n'alimente rien.
- À faire valider par un électronicien avant tout branchement : distances d'isolement dans l'air et en
  surface, tenue de la résistance fusible, essai d'isolement à 3 kV entre L/N et la basse tension.
- Sur le tableau, protéger les deux fils par un petit disjoncteur ou un porte-fusible, et couper avant
  d'ouvrir le boîtier.

## Refaire les fichiers

    /usr/bin/python3 hardware/scripts/carte_din.py implantation   # placement réel lu dans les cartes KiCad
    python3 hardware/scripts/hutschiene4m.py                      # boîtier, contrôles, vues simples
    pip install --target /tmp/bpylib bpy
    python3 hardware/scripts/rendu_din_geometrie.py /tmp/rendu_din
    BPY_LIB=/tmp/bpylib python3 hardware/scripts/rendu_din_blender.py /tmp/rendu_din hardware/hutschiene-4m
    BPY_LIB=/tmp/bpylib python3 hardware/scripts/rendu_din_blender.py /tmp/rendu_din /tmp/apercu carteA carteB
    python3 hardware/scripts/apercu_cartes.py /tmp/apercu hardware/hutschiene-4m

Ce que les images montrent fidèlement : les dimensions, la position des connecteurs, des deux cartes, des
trous et de tous les composants, petits composants compris (positions du routage). Ce qui est illustratif :
la forme exacte du boîtier (arrondis, ouïes, clip), l'étiquette de façade et l'aspect des composants.

## Reste à faire

- Commander des échantillons du boîtier en 4 modules et mesurer l'intérieur.
- Faire relire les deux cartes par un électronicien, surtout la zone 230 V, avant de commander.
- Programme : INA228 (shunt) et écoute CAN. La lecture de l'entrée secteur et le voyant sont écrits
  (`firmware/components/secteur`).
