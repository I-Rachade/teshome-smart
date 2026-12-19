# TES-HOME Hub rév. 0.3 : rail DIN 3 modules, toutes les fonctions

> Concept précédent. La cible actuelle est la version 4 modules, avec la détection du secteur 230 V :
> [../hutschiene-4m/](../hutschiene-4m/). Les scripts de rendu ont été renommés `rendu_din_*.py` et
> dessinent maintenant la version 4 modules ; ces images-ci viennent du commit 6260d01.

Boîtier 53 × 90 × 58 mm (3 modules). Rien n'est retiré par rapport à la version de bureau.

| Changement | Pourquoi |
| --- | --- |
| Deux cartes empilées : carte A 47 × 84 mm (alim, Ethernet, RS485, RS232, horloge, buzzer) et carte B 47 × 40 mm sous la façade (ESP32-S3, ESP32-H2, voyant, boutons, USB-C) | Utilise la profondeur du boîtier au lieu de la largeur |
| Un bornier 5 points A / B / TX / RX / GND au lieu de deux borniers séparés | RS485 et RS232 partagent la masse, gain de 8 mm |
| Borniers débrochables au pas de 3,5 mm (au lieu de 5,08) | Gain de 30 % de largeur, câblage plus facile sur le tableau |
| USB-C vertical sur la façade | Libère la face du bas, accessible sans démonter |
| Liaison des cartes par nappe FFC 16 voies | Fin, pas cher, montage facile en usine |
| Antennes WiFi et Zigbee sous la façade, loin du rail | Meilleure portée qu'au fond contre le métal |
| Deux borniers sur la face du haut : CAN (H, L, G) et shunt (S+, S−) | Lire le pourcentage exact du BMS de la batterie, ou compter le courant quand rien ne communique |

Fichiers : `boitier-din-decoupes.step/.stl` (boîtier avec découpes), `assemblage-din.step`, rendus PNG.
Script : `hardware/scripts/hutschiene3m.py`. Le contrôle d'encombrement passe sans alerte.

À confirmer : profil intérieur du boîtier (parois, gradin, hauteur de façade) sur un échantillon 3 modules.

## Rendus réalistes

`realiste-facade.png`, `realiste-dessous.png`, `realiste-ouvert.png`, `realiste-eclate.png` sont faits avec Blender (Cycles) :

    pip install --target /tmp/bpylib bpy
    python3 hardware/scripts/rendu3m_geometrie.py /tmp/rendu3m
    BPY_LIB=/tmp/bpylib python3 hardware/scripts/rendu3m_blender.py /tmp/rendu3m hardware/hutschiene-3m

Ce que ces images montrent fidèlement : les dimensions, la position des connecteurs, des deux cartes et des gros composants.
Ce qui est illustratif : la forme exacte du boîtier (arrondis, ouïes, clip), l'étiquette de façade, et les petits
composants passifs, placés au hasard pour donner la densité de la carte. Les deux cartes sont reliées par trois
entretoises nylon M2 et une nappe FFC. La carte A est à 9 mm du dos pour laisser la place au logement du rail.

## Place sur la carte A après l'ajout du CAN et du shunt

Les gros composants (connecteurs, puces, inductance, pile, buzzer, vis et entretoises) occupent 44 % de la
carte A, sans chevauchement dans le modèle. La puce CAN isolée (boîtier SOIC-20 large) est la plus
encombrante. Le routage réel dira s'il faut passer la carte A en 4 couches avec des composants des deux
côtés ; la place en surface existe.
