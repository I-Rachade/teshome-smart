idf_component_register(SRCS "felicity_proto.c" "felicity_uart.c"
                       INCLUDE_DIRS "include"
                       REQUIRES rules esp_driver_uart esp_timer)
