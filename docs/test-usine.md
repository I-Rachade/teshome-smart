# Test des prototypes chez le fabricant

But : chaque carte assemblée par JLCPCB ou PCBWay est vérifiée en usine avant l'envoi à Lomé.
Les tarifs et options sont dans le document « TES-HOME Hub : fabricants chinois pour les prototypes ».

## Ce que TES-HOME envoie au fabricant

1. Le fichier binaire du firmware de test (`teshome-hub-test-usine.bin`, à écrire : étape suivante).
2. Cette procédure, traduite en anglais.
3. Deux bouchons RJ45 de rebouclage : RS485 (A↔A d'un second adaptateur USB-RS485 fourni) et RS232
   (TX relié à RX, broches à confirmer).
4. Une alimentation de laboratoire 24 V et une 48 V (ou demander au fabricant les siennes).

## Procédure (environ 3 minutes par carte)

| # | Étape | Résultat attendu |
| --- | --- | --- |
| 1 | Contrôle visuel et AOI (fait d'office par l'assembleur) | Aucun défaut de soudure |
| 2 | Alimenter en 24 V par le bornier, mesurer 5 V et 3,3 V aux points de test | 5,0 V ± 0,15 ; 3,30 V ± 0,1 ; courant < 150 mA |
| 3 | Brancher l'USB-C, programmer le firmware de test (esptool, programmation de l'ESP32-S3 puis de l'ESP32-H2 par le S3) | Programmation OK |
| 4 | Le firmware teste seul : WiFi (balayage), Bluetooth (annonce), Zigbee (H2 répond), Ethernet (lien sur un switch), RS485 et RS232 (rebouclage), horloge, buzzer, bouton | Voyant vert fixe + 2 bips = carte bonne ; rouge clignotant = numéro du test en échec |
| 5 | Inverser la polarité 30 s à 60 V en mesurant le courant, puis rebrancher dans le bon sens à 60 V | Courant inversé < 2 mA, aucun dégât, la carte redémarre |
| 6 | Baisser l'alimentation à 10,0 V | La carte reste allumée, 5 V et 3,3 V dans les tolérances |
| 7 | Mesure de tension (à partir de la rév. 0.3) : appliquer 24,00 V puis 52,00 V, contrôlés au multimètre, et lire la tension affichée par le firmware de test | Écart < 0,5 % (0,12 V à 24 V ; 0,26 V à 52 V) et source « ADS1115 » |
| 8 | Entrée secteur (version rail DIN 4 modules) : essai d'isolement 3 kV~ pendant 1 s entre L+N reliés et le bornier batterie, carte hors tension | Pas de claquage, courant de fuite < 1 mA |
| 9 | Entrée secteur : appliquer 230 V~ sur L / N par un transformateur d'isolement, puis couper | Voyant SECTEUR vert sous tension, rouge moins d'une seconde après la coupure |
| 10 | Noter le numéro de série (adresse MAC lue par le firmware) dans le rapport | Fichier CSV : MAC, résultat, date |

Les cartes en échec reviennent avec le rapport ; elles ne sont pas réparées sans accord de TES-HOME.

## À tester ensuite chez TES-HOME (pas chez le fabricant)

Lecture d'un vrai convertisseur Felicity de chaque modèle vendu, coupure réseau simulée, délestage des
prises Zigbee, 72 h sans arrêt à 45 °C, portée Zigbee dans une maison en béton.
