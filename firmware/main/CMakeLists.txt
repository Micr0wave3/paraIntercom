idf_component_register(SRCS "app_main.c" "app.c"
                       INCLUDE_DIRS "."
                       REQUIRES pi_core pi_board pi_net nvs_flash esp_pm esp_timer esp_driver_gpio)
