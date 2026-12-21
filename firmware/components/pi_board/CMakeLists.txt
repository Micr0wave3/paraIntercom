# Drivers for the paraIntercom board (pins in include/pi_board/pins.h).
idf_component_register(SRCS "src/power.c" "src/input.c" "src/audio.c" "src/display.c" "src/chime.c"
                       INCLUDE_DIRS "include"
                       REQUIRES pi_core esp_driver_gpio esp_driver_i2c esp_driver_i2s esp_driver_pcnt
                                esp_adc esp_lcd esp_pm esp_timer esp_wifi
                       PRIV_REQUIRES esp_hw_support)
