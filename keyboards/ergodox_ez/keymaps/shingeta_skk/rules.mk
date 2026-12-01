FORCE_NKRO = yes
RGBLIGHT_ENABLE = yes
LTO_ENABLE = yes
SRC += shingeta_skk.c shingeta.c shingeta_code.c

LIB_SRC += str_utl.c

$(INTERMEDIATE_OUTPUT)/quantum/keymap_introspection.o: CFLAGS += -include keyboards/ergodox_ez/config.h -include $(KEYMAP_PATH)/config.h -include $(KEYMAP_PATH)/keymap.h
$(INTERMEDIATE_OUTPUT)/quantum/rgblight/rgblight_drivers.o: CFLAGS += -include $(KEYMAP_PATH)/ws2812_compat.h
$(INTERMEDIATE_OUTPUT)/ws2812.o: CFLAGS += -include $(KEYMAP_PATH)/ws2812_compat.h
$(INTERMEDIATE_OUTPUT)/ws2812_bitbang.o: CFLAGS += -include $(KEYMAP_PATH)/ws2812_compat.h
