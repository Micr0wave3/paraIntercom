# Hardware-free logic. Each task adds its .c file to SRCS explicitly.
idf_component_register(SRCS "src/protocol.c"
                       INCLUDE_DIRS "include")
