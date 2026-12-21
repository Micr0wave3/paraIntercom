# Hardware-free logic. Each task adds its .c file to SRCS explicitly.
idf_component_register(SRCS "src/protocol.c" "src/peers.c" "src/jitter.c" "src/callflow.c" "src/battery.c" "src/volume.c" "src/setup_form.c" "src/ui.c" "src/text.c"
                       INCLUDE_DIRS "include")
