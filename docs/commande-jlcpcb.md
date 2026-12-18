# Commander les 5 prototypes chez JLCPCB

Fichiers (dans `hardware/kicad/fabrication/`) :
- `teshome-hub-rev0.1-gerber.zip` : la carte (Gerber + perçages)
- `bom-jlcpcb.csv` : la liste des composants
- `cpl-jlcpcb.csv` : la position de chaque composant

Le prix exact s'affiche pendant la commande ; rien n'est payé avant la dernière étape.

## 1. La carte nue

1. Sur jlcpcb.com, se connecter, puis « Order now » et « Add gerber file » : choisir le ZIP.
2. Vérifier ce que JLCPCB détecte : **4 couches**, **100 × 70 mm**.
3. Régler :
   - PCB Qty : **5**
   - PCB Thickness : 1.6 mm
   - Surface Finish : **ENIG** (pastilles plates, mieux pour les modules ESP32 et le W5500)
   - Specify Stackup : JLC04161H-7628 (par défaut)
   - Remove Order Number : « Specify a location » si proposé gratuitement, sinon laisser
   - Le reste par défaut

## 2. L'assemblage

1. Activer **PCB Assembly**, type **Standard** (obligatoire : prises RJ45 et bornier traversants).
2. Assemble side : **Top Side**. PCBA Qty : **5** (ou 2 pour réduire le coût du premier essai).
3. « Confirm », puis envoyer `bom-jlcpcb.csv` et `cpl-jlcpcb.csv`.
4. Écran de correspondance des composants :
   - 18 composants ont déjà leur référence LCSC (ESP32-S3, ESP32-H2, W5500, ADM2587E, alimentations,
     prises…). Vérifier qu'ils sont « en stock ».
   - Pour les résistances et condensateurs, JLCPCB propose une pièce : accepter si la valeur, le boîtier
     (0603, 0805…) et la tension correspondent. Préférer les pièces « Basic » (moins chères).
   - **TP1** (pastille de test) : cocher « Do not place ».
   - **BT1** (support de pile) et **JP2** (barrette) : si aucune pièce ne correspond, « Do not place » et les
     souder à Lomé.
   - Si une pièce est en rupture : prendre l'équivalent proposé de même valeur et même boîtier, ou noter la
     référence pour me la donner.
5. Écran de placement : regarder l'aperçu. Chaque composant doit être posé sur ses pastilles. Si un
   composant est tourné (souvent les connecteurs, l'USB-C, le quartz), le tourner dans l'aperçu.
   **Point à vérifier en priorité** : l'ESP32-S3 et l'ESP32-H2 avec l'antenne vers le bord arrière.
6. Ajouter au panier, payer, choisir la livraison (DHL vers Lomé ou vers l'Allemagne).

## 3. Contrôles faits par JLCPCB et par nous

- JLCPCB contrôle chaque carte à l'œil automatique (AOI) et aux rayons X pour les composants sans pattes
  visibles. Le test de fonctionnement en usine demande un firmware de test qui n'existe pas encore : pour ce
  premier lot, le test complet se fait chez TES-HOME avec [la procédure](test-usine.md).
- À la réception : d'abord alimenter une seule carte en 24 V par une alimentation limitée à 200 mA, mesurer
  5 V et 3,3 V, puis brancher l'USB-C.

## Ce qui n'a pas été relu par un électronicien

Brochages pris sans fiche définitive : LED de la prise LAN (au pire elles ne s'allument pas), empreinte de
l'ESP32-H2-MINI-1, LED RGB, prise « FELICITY 232 ». Les détails sont dans `hardware/README.md`.
