# Commander les prototypes chez JLCPCB

Ce guide vaut pour la version rail DIN 4 modules : **deux cartes, donc deux commandes de carte dans le même
panier**. L'ancienne carte de bureau (rév. 0.1) est à la fin.

Avant de commander : les deux cartes n'ont pas été relues par un électronicien. La carte A porte du 230 V.
La liste de ce qui reste à vérifier est dans [hardware/kicad-din/README.md](../hardware/kicad-din/README.md).

Le prix exact s'affiche pendant la commande ; rien n'est payé avant la dernière étape.

## Les fichiers

Dans `hardware/kicad-din/fabrication/` :

| | Carte A (alimentation et liaisons) | Carte B (processeur et façade) |
| --- | --- | --- |
| Carte nue | `carte-a/teshome-hub-din-carte-a-rev0.3-gerber.zip` | `carte-b/teshome-hub-din-carte-b-rev0.3-gerber.zip` |
| Liste des composants | `carte-a/carte-a-bom-jlcpcb.csv` (67 lignes) | `carte-b/carte-b-bom-jlcpcb.csv` (15 lignes) |
| Positions | `carte-a/carte-a-cpl-jlcpcb.csv` (112 composants) | `carte-b/carte-b-cpl-jlcpcb.csv` (28 composants) |
| Taille | 65 × 84 mm | 65 × 40 mm |
| Faces à assembler | Dessus seulement | Dessus, et dessous pour un seul composant (J10, connecteur de nappe) |

## 1. La carte nue (à faire une fois par carte)

1. Sur jlcpcb.com, se connecter, puis « Order now » et « Add gerber file » : choisir le ZIP.
2. Vérifier ce que JLCPCB détecte : **4 couches**, et la taille du tableau ci-dessus.
3. Régler :
   - PCB Qty : **5**
   - PCB Thickness : 1.6 mm
   - Surface Finish : **ENIG** (pastilles plates, mieux pour les modules ESP32, le W5500 et la nappe au pas
     de 0,5 mm)
   - Le reste par défaut
4. Carte A seulement : regarder dans l'aperçu que la **fente** sous l'optocoupleur (en haut, entre la zone
   230 V et le reste) est bien découpée. Si l'aperçu ne la montre pas, l'écrire dans la case de remarque :
   « Please mill the 1.5 × 8 mm slot drawn on the Edge.Cuts layer under U13 ».
5. Carte B seulement : le trou rond de 2,2 mm en haut au milieu, sans cuivre, est voulu (entretoise).

## 2. L'assemblage

1. Activer **PCB Assembly**, type **Standard** (obligatoire : prise RJ45, borniers, varistance et résistance
   fusible sont traversants).
2. Assemble side : **Top Side** pour la carte A ; **Both Sides** pour la carte B.
3. « Confirm », puis envoyer la nomenclature et les positions de la carte.
4. Écran de correspondance des composants :
   - Les pièces qui ont déjà leur numéro LCSC (ESP32-S3, ESP32-H2, W5500, ADM2587E, alimentations, prise
     RJ45, bobine, LED) : vérifier qu'elles sont en stock.
   - Les pièces sans numéro (56 lignes sur la carte A, 11 sur la carte B) : JLCPCB propose une pièce pour
     les résistances et condensateurs courants. Accepter si la valeur, le boîtier (0603, 0805, 1206…) et la
     tension correspondent. Pour les autres, chercher la référence fabricant de la colonne
     « Manufacturer Part ».
   - **À ne pas remplacer par un équivalent sans avis** : les trois résistances 68 kΩ de la zone 230 V
     (boîtier 1206, tenue 200 V au moins), la résistance fusible 10 Ω, la varistance 275 V~,
     l'optocoupleur LTV-814S, les condensateurs 100 V de l'entrée batterie, la résistance de mesure
     100 kΩ à 0,1 %.
   - Si une pièce est en rupture : noter sa référence et me la donner, je cherche un remplaçant.
5. Écran de placement : regarder l'aperçu. Chaque composant doit être posé sur ses pastilles. JLCPCB tourne
   parfois un composant d'un quart ou d'un demi-tour par rapport au fichier : le corriger dans l'aperçu.
   **À regarder en priorité** : les deux modules ESP32 (antenne vers le bord haut de la carte B), les
   circuits à pattes (point de la patte 1), les diodes, la prise USB-C, le connecteur de nappe sous la
   carte B.
6. Ajouter au panier, recommencer pour l'autre carte, payer, choisir la livraison.

## 3. Ce qui n'est pas posé par JLCPCB

| Pièce | Pourquoi | À faire |
| --- | --- | --- |
| BT1, pile CR1220 à picots (carte A) | Les piles au lithium ne voyagent pas soudées sur les cartes | L'acheter à part et la souder à la réception, en respectant le + imprimé |
| JP2, JP3 (carte A) | Ce sont deux pastilles à relier par une goutte de soudure, pas des pièces | Les fermer seulement si la boîte est au bout d'un bus RS485 (JP2) ou CAN (JP3) : cela met la résistance de fin de ligne de 120 Ω |
| TP1 (carte B) | Simple pastille de mesure | Rien |
| Nappe FFC 30 voies, pas de 0,5 mm, contacts du même côté, 50 à 60 mm | Ce n'est pas un composant soudé | L'acheter à part (LCSC ou autre). Longueur à confirmer sur le premier montage |
| Fiches à vis qui vont dans les embases J1, J3 et J8 | Ce sont les parties débrochables | Les acheter à part : 2 et 10 bornes au pas de 3,5 mm, 2 bornes au pas de 5,08 mm |
| 3 entretoises nylon M2 entre les deux cartes (environ 33 mm dans le modèle), vis M2 | Mécanique | Hauteur à confirmer sur l'échantillon de boîtier |

## 4. Contrôles

- JLCPCB contrôle chaque carte à l'œil automatique (AOI) et aux rayons X pour les composants sans pattes
  visibles. Le test de fonctionnement en usine demande un firmware de test qui n'existe pas encore : pour ce
  premier lot, le test complet se fait chez TES-HOME avec [la procédure](test-usine.md).
- À la réception : assembler une seule paire de cartes avec la nappe, alimenter en 24 V par une alimentation
  limitée à 200 mA, mesurer 5 V et 3,3 V, puis brancher l'USB-C.
- **Ne brancher le 230 V sur J8 qu'après la relecture par un électronicien et l'essai d'isolement** prévu
  dans la procédure de test. Sans rien sur J8, la boîte fonctionne : elle prend l'état du secteur auprès du
  convertisseur.

## Ancienne carte de bureau (rév. 0.1)

Fichiers dans `hardware/kicad/fabrication/` : `teshome-hub-rev0.1-gerber.zip`, `bom-jlcpcb.csv`,
`cpl-jlcpcb.csv`. Carte de 100 × 70 mm, 4 couches, assemblage sur le dessus seulement, mêmes réglages que
ci-dessus. Elle n'a ni la mesure par shunt, ni le CAN, ni la détection du secteur, et ne se monte pas sur
rail DIN : elle n'est plus la cible.
