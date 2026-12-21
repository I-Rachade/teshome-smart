# Boîtier rail DIN à imprimer en 3D

> **Remplacé le 21/12/2026** : la cible est maintenant le boîtier du commerce LK-DR03, avec les cartes rév. 0.4
> (65 × 82 et 65 × 38 mm), voir [hardware/boitier-lk-dr03/](/hardware/boitier-lk-dr03/). Ce dossier décrit les cartes
> rév. 0.3 (65 × 84 et 65 × 40 mm). Ses scripts lisent `kicad-din/implantation.json`, qui décrit désormais la
> rév. 0.4 : ne pas les relancer sans les adapter.

Boîtier de 4 modules, 71 × 90 × 58 mm, pour les cartes A et B de `hardware/kicad-din` (rév. 0.3), telles qu'elles
sont routées aujourd'hui. Les pièces sont produites par `hardware/scripts/boitier_impression.py` à partir du
placement réel des composants (`implantation.json`).

Ce boîtier sert à essayer les prototypes. Une pièce imprimée n'est pas une isolation certifiée : tant que
l'entrée 230 V n'a pas été relue par un électronicien, ne branche pas le secteur sur un boîtier imprimé
hors d'un banc d'essai.

## Pièces

| Fichier | Nombre | Taille (mm) | Volume | Sens d'impression | Supports |
|---|---|---|---|---|---|
| `teshome-hub-din-socle.stl` | 1 | 67 × 95 × 10 | 22 cm³ | dos sur le plateau | aucun |
| `teshome-hub-din-capot.stl` | 1 | 71 × 90 × 58 | 40 cm³ | façade sur le plateau | sous les deux gradins, depuis le plateau seulement |
| `teshome-hub-din-entretoise-x3.stl` | 3 | Ø 4,5 × 33,4 | 0,5 cm³ | debout | aucun, ajouter une bordure |
| `teshome-hub-din-poussoir.stl` | 1 | Ø 7,5 × 3,8 | 0,1 cm³ | collerette sur le plateau | aucun |
| `teshome-hub-din-guide-lumiere-x2.stl` | 2 | Ø 4,6 × 10,8 | 0,1 cm³ | collerette sur le plateau | aucun, filament transparent |

Les fichiers STL sont déjà tournés dans le bon sens. `teshome-hub-din-boitier.step` contient les pièces en
position montée, `teshome-hub-din-assemblage.step` y ajoute les deux cartes et leurs composants.

## Réglages

- Matière : PETG, ou mieux un filament ignifugé (PETG V0, ABS-FR, PC-FR). Pas de PLA : la languette du clip
  casse et le boîtier se déforme à 50 °C.
- Buse 0,4 mm, couches de 0,2 mm, 3 périmètres, remplissage 20 %.
- Capot : supports « depuis le plateau seulement ». Rien à l'intérieur n'en demande.
- Guides de lumière : PETG transparent, 100 % de remplissage, couches de 0,1 mm.

## Visserie

| Vis | Nombre | Où |
|---|---|---|
| M2 × 6, tête cylindrique ou bombée de 4 mm au plus | 4 | carte A sur les colonnettes du socle (H1 à H4) |
| M2 × 8, même tête | 3 | par la façade : capot, carte B, entretoise |
| M2 × 10, même tête | 2 | par le dos : socle, carte A, entretoise (H5 et H6) |

Les vis taraudent le plastique dans des avant-trous de 1,8 mm. Serrer doucement.

## Montage

1. Visser la carte A sur le socle avec les quatre vis M2 × 6.
2. Poser le capot façade vers le bas. Glisser les deux guides de lumière dans les cheminées et le poussoir
   dans son trou.
3. Poser la carte B sur les trois colonnettes du capot, composants vers la façade. Tenir chaque entretoise
   derrière la carte et la visser par la façade avec une vis M2 × 8.
4. Brancher la nappe sur les deux cartes.
5. Refermer le capot sur le socle : il descend par-dessus les connecteurs, le socle entre entre ses quatre parois.
6. Visser les deux M2 × 10 par le dos.
7. Sur le rail : accrocher le haut, appuyer sur le bas jusqu'au clic. Pour décrocher, tirer la tirette vers le
   bas avec un tournevis.

## Ce qui a été vérifié, et ce qui ne l'a pas été

Vérifié par calcul sur le modèle : chaque pièce est un solide fermé, aucune pièce n'en traverse une autre,
aucune ne touche une carte ni un composant, aucun composant ne se trouve sous une colonnette, une cheminée
ou une entretoise.

Pas vérifié, à contrôler sur la première impression :

- la hauteur réelle des boutons (9 mm dans le modèle) et de la prise USB-C (10 mm) : elles fixent la
  longueur du poussoir et l'ouverture USB ;
- la hauteur des fiches des borniers une fois enfichées (12,4 mm prévus en bas, 16,5 mm côté secteur) ;
- la raideur de la languette du clip et la tenue sur un vrai rail de 35 mm (ailes de 1 à 1,5 mm) ;
- les jeux d'emboîtement (0,2 mm) : ils dépendent de l'imprimante.

Rien de tout cela n'a encore été imprimé.
