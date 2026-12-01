// Include the keyboard post-config here so its numeric definition happens
// before the WS2812 driver repeats the same value via RGBLIGHT_LED_COUNT.
#include "keyboards/ergodox_ez/post_config.h"
#undef WS2812_LED_COUNT
#define WS2812_LED_COUNT RGBLIGHT_LED_COUNT
