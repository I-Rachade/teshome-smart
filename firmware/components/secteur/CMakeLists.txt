idf_component_register(SRCS "secteur_calc.c" "secteur.c"
                       INCLUDE_DIRS "include"
                       PRIV_REQUIRES esp_driver_gpio esp_timer nvs_flash)
