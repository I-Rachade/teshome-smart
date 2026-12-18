# TES-HOME Hub rév. 0.2 : version rail DIN (Hutschiene)

Boîtier acheté : ABS 90 × 84 × 57 mm, IP54, modèle 0-05 (Alibaba, Shenzhen Kelaimei), environ 930 FCFA pièce.
Seules les cotes extérieures sont connues : le profil intérieur de `scripts/hutschiene.py` est supposé
(paroi 2 mm, corps large sur 34 mm, face avant de 45 mm) et doit être remplacé par les cotes mesurées.

## Concept

- **Carte principale 78 × 84 mm** posée au fond, composants vers l'avant.
- **Tous les câbles par le bas** : RJ45 LAN, bornier alimentation 12–60 V (2 pts), bornier RS485 A/B/GND
  (3 pts, isolé), bornier RS232 TX/RX/GND (3 pts), USB-C atelier. Vis des borniers accessibles par des trous
  dans l'épaulement avant. Les RJ45 Felicity deviennent des borniers : câblage standard en tableau.
- **Antennes en haut**, loin du rail métallique et des câbles. Pour un tableau métallique : modules
  ESP32-S3-WROOM-1U et ESP32-H2-MINI-1U (mêmes pastilles) avec antenne externe.
- **Carte de façade 40 × 40 mm** derrière la face avant de 45 mm : voyant RGB, bouton d'appairage, reset,
  reliée par une nappe 10 fils.
- Le boîtier est percé (gabarit : `boitier-din-decoupes.step`), pas imprimé.

## À faire

1. Mesurer un échantillon (ou plan du vendeur) et corriger `BOX` dans `scripts/hutschiene.py`.
2. Mettre à jour le schéma (borniers, connecteur de nappe, carte de façade) et refaire les deux cartes KiCad.
