# Boîtier du commerce LK-DR03 (Shiny Enclosure), 88 × 72 × 59 mm

Boîtier choisi par Rachade le 19 décembre 2026 pour la version rail DIN :
[page du vendeur](https://www.alibaba.com/product-detail/88-72-59mm-Diy-Plastic-Industrial_1601040536747.html),
Shenzhen Shiny Enclosure Technology Co., Ltd., modèle LK-DR03, ABS gris clair, 58 à 61 g, à l'unité.
Le vendeur perce, sérigraphie, grave et pose des étiquettes sur demande, et annonce des plans PDF, CAO et 3D.

Depuis le 21 décembre 2026, les cartes rév. 0.4 de [../kicad-din/](../kicad-din/) sont dessinées pour ce boîtier.

## Ce que dit le plan du vendeur

Cotes écrites sur son plan : 72 × 87,5 × 58,7 mm, façade 68 × 43 mm, paroi 2 mm, fente 57,1 × 5,5 mm
au-dessus de chaque rangée de bornes.

Cotes relevées à la règle sur ce même plan (image de 965 × 573 points, donc à 0,3 mm près, à confirmer
sur le fichier 3D ou un échantillon) : dos du socle à 4,1 mm du fond des crochets, dessus des colonnettes à
13,0 mm, dessus du premier gradin à 30,2 mm, du deuxième à 49,4 mm, deuxième gradin à 13,1 mm de chaque
extrémité, colonnettes à 18,7 mm de chaque extrémité, nervures de guidage sur les flancs.

## Comment les cartes rév. 0.4 tiennent dedans

![Coupe dans la longueur](ajustement/coupe-longueur.png)

| | Rév. 0.3 (boîtier supposé 71 × 90 × 58) | Rév. 0.4 (LK-DR03) |
|---|---|---|
| Carte A | 65 × 84 mm : 0,5 mm trop haute pour l'intérieur de 83,5 mm | 65 × 82 mm, centrée : 0,75 mm de jeu à chaque bout, 1,5 mm sur chaque flanc |
| Carte B | 65 × 40 mm | 65 × 38 mm : tout ce qui monte dans le nez de la façade (43 mm, 39 mm à l'intérieur) y tient |
| Bornier 230 V | MSTBA 2,5 au pas de 5,08, environ 15 mm de haut avec la fiche : ne passe pas sous le premier gradin | MC 1,5/2-G-5,08 (même famille que les autres borniers, 320 V), environ 12 mm avec la fiche |
| Fixation de la carte A | Sur les colonnettes moulées, dont on ne connaît pas la position en largeur | Sur 4 entretoises nylon M2 de 6 mm, vis M2 × 8 par l'arrière du fond, dans 4 trous percés (feuille 5) |
| Carte B | Entretoises de la carte A | Inchangé : entretoises nylon M2 de 30 mm + rondelle nylon de 1 mm |

Hauteurs (z depuis le fond des crochets du rail) : fond intérieur 6,1 ; carte A 12,1 à 13,7 ; carte B 44,7 à 46,3 ;
toit du premier gradin 28,2 ; toit du deuxième 47,4 ; façade 56,7 (intérieur).

Marges calculées par `hardware/scripts/lkdr03.py` (fichier `ajustement/ajustement.json`) :

| Pièce | Marge |
|---|---|
| Prise RJ45 sous le toit du premier gradin | 1,1 mm |
| Borniers batterie et 10 points | 3,5 mm |
| Bornier 230 V | 2,5 mm |
| USB-C derrière la façade (intérieur) | 0,4 mm |
| Composants de la carte A sous la carte B | 15 mm |

Le contrôle ne trouve aucune collision entre un composant et le boîtier. Il travaille sur des boîtes englobantes
et sur des hauteurs relevées sur les fiches ou estimées : il ne remplace pas l'essai sur un échantillon.

![Carte A dans le fond](ajustement/vue-dessus.png)

## Les petites modifications du boîtier

Toutes sont dans les plans rév. B, à faire par le vendeur (il perce et usine sur demande) ou à la main sur les
premiers échantillons :

1. **Façade** (feuille 1) : cinq ouvertures, voyants, bouton, reset, USB-C.
2. **Extrémité basse** (feuille 2) : une ouverture de 64 mm pour la prise RJ45 et les 12 bornes. L'ouverture de
   série fait 57,1 mm : elle est élargie des deux côtés.
3. **Extrémité haute** (feuille 3) : une seule ouverture de 10,9 mm pour la fiche 230 V. L'ouverture de série
   (57 mm) doit être fermée : version fermée du vendeur ou cache collé.
4. **Fond** (feuille 5, nouvelle) : 4 trous de 2,2 mm pour les vis des entretoises. Les trous B1, B3 et B4 sont
   hors des lèvres du rail ; B2 est dans le creux central du rail, où la tête de vis a la place.
5. **Colonnettes moulées** : la carte A est posée 0,9 mm plus bas que leur sommet. Les couper à 12,0 mm du fond
   des crochets, ou les supprimer. Raison : la prise RJ45 (13,4 mm) ne laissait que 0,2 mm sous le toit du
   premier gradin avec la carte posée sur les colonnettes.
6. **Nervures des flancs** : la carte A a 1,5 mm de jeu de chaque côté. Si les nervures dépassent, les raboter
   au niveau de la carte.
7. **Marquage** (feuille 4).

## Ce qui reste à vérifier sur un échantillon

- Toutes les cotes relevées à la règle (gradins, dos, colonnettes, nervures), surtout la hauteur du toit du
  premier gradin, dont dépend la marge de la prise RJ45.
- La hauteur réelle de la prise USB-C verticale (10 mm supposés). Si elle est plus courte, la rondelle sous la
  carte B se remplace par une plus épaisse.
- La hauteur du bornier MC 1,5 au pas de 5,08 avec sa fiche (environ 12 mm supposés).
- Le mécanisme du clip de rail au dos : les têtes de vis du fond ne doivent pas le gêner.

## Fichiers

| Fichier | Contenu |
|---|---|
| `tes-home-hub-lk-dr03-drawings-revB.pdf` | Les cinq feuilles à envoyer au vendeur, en anglais |
| `lk-dr03-revB-1-front-openings.*` | Cinq ouvertures de façade, cotées depuis le centre de la façade |
| `lk-dr03-revB-2-bottom-end.*` | Ouverture basse : RJ45 et douze bornes |
| `lk-dr03-revB-3-top-end.*` | Ouverture haute : borne 230 V |
| `lk-dr03-revB-4-printing.*` | Marquage |
| `lk-dr03-revB-5-base.*` | Fond : quatre trous, colonnettes à raccourcir |
| `cotes.json` | Les cotes en clair |
| `ajustement/` | Contrôle des cartes dans le boîtier : coupe, vue du fond, cotes de montage, assemblage STEP simplifié |

Les feuilles sont produites par `hardware/scripts/plan_boitier_lkdr03.py`, le contrôle par
`hardware/scripts/lkdr03.py`, tous deux à partir de `hardware/kicad-din/implantation.json` (cartes centrées dans
le boîtier) :

    python3 -I hardware/scripts/lkdr03.py              # matplotlib ; build123d pour le STEP
    python3 -I hardware/scripts/plan_boitier_lkdr03.py # cairosvg, pypdf

La révision B reste marquée « préliminaire » : les positions en largeur sont justes, les hauteurs attendent un
échantillon ou le fichier 3D du vendeur.
