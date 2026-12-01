FORCE_NKRO = yes
SRC += shingeta_skk.c shingeta.c shingeta_code.c

LIB_SRC += str_utl.c

$(INTERMEDIATE_OUTPUT)/quantum/keymap_introspection.o: CFLAGS += -include keyboards/ergodox_ez/config.h -include $(KEYMAP_PATH)/config.h -include $(KEYMAP_PATH)/keymap.h
