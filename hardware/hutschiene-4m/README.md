# TES-HOME Hub rév. 0.3 : rail DIN 4 modules, avec détection du secteur 230 V

Boîtier 71 × 90 × 58 mm (4 modules). C'est la cible actuelle. Elle reprend tout le concept 3 modules
([../hutschiene-3m/](../hutschiene-3m/)) et ajoute l'entrée 230 V qui dit si le secteur public est là, et son
voyant en façade. Le passage à 4 modules donne la place d'isoler cette entrée du reste.

Rien n'est fabriqué. Les dimensions intérieures du boîtier sont supposées : à confirmer sur un échantillon.

| Fichier | Contenu |
| --- | --- |
| [apercu-carteA.png](apercu-carteA.png) | Carte A vue de dessus, 26 repères et leur rôle, cotes, zone 230 V |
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
| Bas | Batterie + / − | 10 à 60 V, alimente la boîte et mesure la tension |
| Bas | A / B / TX / RX / G | RS485 et RS232 vers le convertisseur |
| Bas | CAN H / L / G | BMS ou convertisseur en CAN |
| Bas | Shunt S+ / S− | Deux fils fins venant du shunt, sur le câble négatif de la batterie |
| Haut | Secteur L / N | 230 V~ pris avant le convertisseur, pour la détection seulement |
| Façade | USB-C | Programmation et diagnostic |

Règle de câblage : toute la basse tension en bas, le 230 V seul en haut. On ne peut pas se tromper de
bornier, et les fils secteur ne croisent pas les fils de mesure. Le bornier secteur est gris, au pas de
5,08 mm ; les autres sont verts, au pas de 3,5 mm.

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
- Les gros composants occupent 38 % de la carte A, sans chevauchement dans le modèle. Le routage réel
  fixera le placement final.

## La zone 230 V

- Elle occupe le coin haut droit de la carte A (24 × 24 mm) : bornier, résistance fusible, varistance, trois
  résistances 68 kΩ. L'optocoupleur est à cheval sur la limite, avec une fente fraisée dessous.
- Aucun autre composant ni cuivre à moins de 8 mm. `hutschiene4m.py` le contrôle à chaque lancement, en plus
  des chevauchements et des hauteurs.
- Le courant est limité à environ 1 mA ; l'entrée ne sert qu'à détecter, elle n'alimente rien.
- À faire valider par un électronicien avant tout branchement : distances d'isolement dans l'air et en
  surface, tenue de la résistance fusible, essai d'isolement à 3 kV entre L/N et la basse tension.
- Sur le tableau, protéger les deux fils par un petit disjoncteur ou un porte-fusible, et couper avant
  d'ouvrir le boîtier.

## Refaire les fichiers

    python3 hardware/scripts/hutschiene4m.py                      # boîtier, contrôles, vues simples
    pip install --target /tmp/bpylib bpy
    python3 hardware/scripts/rendu_din_geometrie.py /tmp/rendu_din
    python3 hardware/scripts/rendu_din_geometrie.py /tmp/rendu_din_net --sans-passifs
    BPY_LIB=/tmp/bpylib python3 hardware/scripts/rendu_din_blender.py /tmp/rendu_din hardware/hutschiene-4m
    BPY_LIB=/tmp/bpylib python3 hardware/scripts/rendu_din_blender.py /tmp/rendu_din_net /tmp/apercu carteA carteB
    python3 hardware/scripts/apercu_cartes.py /tmp/apercu hardware/hutschiene-4m

Ce que les images montrent fidèlement : les dimensions, la position des connecteurs, des deux cartes et des
gros composants. Ce qui est illustratif : la forme exacte du boîtier (arrondis, ouïes, clip), l'étiquette de
façade, et dans les rendus réalistes les petits composants passifs, placés au hasard pour donner la densité.
Les aperçus des cartes ne montrent que les composants réellement placés.

## Reste à faire

- Commander des échantillons du boîtier en 4 modules et mesurer l'intérieur.
- Dessiner les deux cartes dans KiCad (placement, routage, fichiers de fabrication).
- Programme : lecture de l'entrée secteur et voyant, INA228, écoute CAN.
