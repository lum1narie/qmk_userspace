FORCE_NKRO = yes
SRC += lum1narie.c

$(INTERMEDIATE_OUTPUT)/quantum/keymap_introspection.o: CFLAGS += -include keyboards/ergodox_ez/config.h -include $(KEYMAP_PATH)/config.h -include $(KEYMAP_PATH)/keymap.h
