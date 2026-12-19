# Boîtier du commerce LK-DR03 (Shiny Enclosure), 88 × 72 × 59 mm

Boîtier choisi par Rachade le 19 décembre 2026 pour la version rail DIN :
[page du vendeur](https://www.alibaba.com/product-detail/88-72-59mm-Diy-Plastic-Industrial_1601040536747.html),
Shenzhen Shiny Enclosure Technology Co., Ltd., modèle LK-DR03, ABS gris clair, 58 à 61 g, à l'unité.
Le vendeur perce, sérigraphie, grave et pose des étiquettes sur demande, et annonce des plans PDF, CAO et 3D.

## Ce que dit le plan du vendeur

Cotes écrites sur son plan : 72 × 87,5 × 58,7 mm, façade 68 × 43 mm, paroi 2 mm, fente 57,1 × 5,5 mm
au-dessus de chaque rangée de bornes.

Cotes relevées à la règle sur ce même plan (image de 965 × 573 points, donc à 0,3 mm près, à confirmer
sur le fichier 3D) : dos du socle à 4,1 mm du fond des crochets, dessus des colonnettes à 13,0 mm,
dessus du premier gradin à 30,2 mm, du deuxième à 49,4 mm, deuxième gradin à 13,1 mm de chaque extrémité,
colonnettes à 18,7 mm de chaque extrémité, nervures de guidage sur les flancs.

## Ce que cela change pour nos cartes

Les cartes de `kicad-din` ont été dessinées pour un boîtier supposé de 71 × 90 × 58 mm. Dans le LK-DR03 :

- la carte A fait 84 mm de haut, l'intérieur n'en fait que 83,5 : elle doit passer à 82 mm environ ;
- ses quatre trous de vis doivent venir sur les colonnettes du socle, dont on ne connaît pas encore la position ;
- il reste environ 13,6 mm entre le dessus de la carte A et le toit du premier gradin : la prise RJ45 (13,4 mm)
  passe de justesse, les fiches au pas de 3,5 mm (11,1 mm) passent, la fiche secteur MSTB (15 mm) ne passe pas ;
- la carte B (65 × 40 mm) tient derrière la façade, à environ 15 mm de celle-ci, si les nervures des flancs
  laissent passer ses 65 mm de large ;
- l'extrémité haute du boîtier de série est ouverte sur 57 mm : côté 230 V il faut une version fermée ou un cache.

Rien de cela n'est tranché tant que le vendeur n'a pas envoyé son fichier 3D.

## Fichiers

| Fichier | Contenu |
|---|---|
| `tes-home-hub-lk-dr03-drawings-revA.pdf` | Les quatre feuilles à envoyer au vendeur, en anglais |
| `lk-dr03-revA-1-front-openings.*` | Cinq ouvertures de façade, cotées depuis le centre de la façade |
| `lk-dr03-revA-2-bottom-end.*` | Ouverture basse : RJ45 et douze bornes |
| `lk-dr03-revA-3-top-end.*` | Ouverture haute : borne 230 V |
| `lk-dr03-revA-4-printing.*` | Marquage |
| `cotes.json` | Les cotes en clair |

Les feuilles sont produites par `hardware/scripts/plan_boitier_lkdr03.py` à partir de
`hardware/kicad-din/implantation.json`, cartes centrées dans le boîtier. La révision A est provisoire :
les positions en largeur sont justes, les hauteurs des ouvertures d'extrémité attendent le fichier 3D.
