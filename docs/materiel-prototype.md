# Matériel du kit prototype

Objectif du kit : lire un convertisseur Felicity et allumer ou éteindre une prise Tuya Zigbee selon la
batterie, avant de dessiner la carte TES-HOME.

## À commander

| Qté | Article | Référence | Où | Rôle |
| --- | --- | --- | --- | --- |
| 1 | Carte ESP Thread Border Router / Zigbee Gateway (ESP32-S3 + ESP32-H2) | ESP Thread BR-Zigbee GW | [DigiKey](https://www.digikey.ch/en/products/detail/espressif-systems/ESP-THREAD-BR-ZIGBEE-GW/21292142), Mouser, boutique Espressif | Cerveau + radio Zigbee |
| 1 | Carte fille Ethernet (W5500) | ESP Thread BR-Zigbee GW_SUB | Espressif ([doc](https://docs.espressif.com/projects/esp-thread-br/en/latest/hardware_platforms.html)) | Liaison câblée au routeur |
| 1 | Module RS485 isolé 3,3 V avec broche DE/RE | à base d'ADM2587E ou équivalent | Revendeur électronique | Modbus vers le Felicity (RS485) |
| 1 | Module RS232 3,3 V | MAX3232 | Revendeur électronique | Pour les Felicity à port RS232 |
| 2 | Câble réseau RJ45 à couper | — | — | Câble vers le port COM du convertisseur |
| 2 | Prise connectée Tuya **Zigbee** (pas WiFi) | au choix | — | Appareil piloté pour le test |
| 1 | Convertisseur DC-DC 48 V → 5 V, 2 A | — | — | Alimenter le kit depuis la batterie pendant la coupure |
| 1 | Câbles Dupont, petite boîte | — | — | Montage |

Les prix et délais sont à vérifier au moment de la commande.

## Câblage (à confirmer sur la carte reçue)

- Module RS485 : TX → GPIO 17, RX → GPIO 18, DE/RE → GPIO 8, 3,3 V, GND. Les broches se règlent dans
  `idf.py menuconfig` (menu « TES-HOME Hub ») ; vérifier qu'elles sont libres sur le kit.
- Câble RJ45 vers le Felicity : A/B du RS485 sur les broches 3 et 4 du RJ45 pour les T-REX (parfois 5 et 6)
  d'après [ha_felicity](https://github.com/partach/ha_felicity). Vérifier dans le manuel du modèle avant de
  brancher.
- Si le convertisseur lit déjà la batterie en RS485, ne pas brancher le boîtier sur la batterie : un seul
  maître à la fois.
