# Hardware-free logic. Each task adds its .c file to SRCS explicitly.
idf_component_register(SRCS "src/protocol.c" "src/peers.c" "src/jitter.c" "src/callflow.c"
                       INCLUDE_DIRS "include")
