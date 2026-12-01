#include QMK_KEYBOARD_H
#include "keymap.h"

#include <avr/pgmspace.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "action_layer.h"
#include "ergodox_ez.h"
#include "keymap_japanese.h"  // at quantum\keymap_extras
#include "quantum.h"
#include "shingeta.h"
#include "wait.h"

// supposed to used as ja-jp input keyboaord

// clang-format off

// clang-format on

#ifdef LUM_DEBUG_ENABLE
// ### DEBUG ###
// ========================================
/**
 * @brief send string shows active layers
 *
 * ex. when layer 0 3 12 is on, send "active layer: 03C"
 */
void send_layer(void) {
#define PREAMBLE_LAYER "active layer' "
  SEND_STRING(PREAMBLE_LAYER);

  for (uint8_t layer_no = 0; layer_no <= 31; layer_no++) {
    if (IS_LAYER_ON(layer_no)) {
      // send keycode if some layer is on
      uint8_t keycode_layer_no;
      if (layer_no == 0) {
        keycode_layer_no = (KC_0);
      } else if (layer_no < 10) {
        keycode_layer_no = (KC_Z + layer_no);
      } else {
        // {10 ~ 31} -> {'A' ~ 'V'}
        keycode_layer_no = (KC_A + layer_no - 10);
      }
      register_code(keycode_layer_no);
      unregister_code(keycode_layer_no);
    }
  }
  return;
}
// ========================================
#endif  // LUM_DEBUG_ENABLE

/**
 * @brief 5 times ESC to reset keyboard or just send ESC
 */
void esc_reset(tap_dance_state_t *state, void *user_data) {
  if (state->count >= 5) {
    reset_keyboard();
  } else {
    for (int i = 0; i < state->count; ++i) {
      register_code(KC_ESC);
      wait_ms(10);
      unregister_code(KC_ESC);
      wait_ms(100);
    }
  }
}

/**
 * @brief single tap will enable layer SGTA and more taps will enable layer MISC
 */
void tgl_sgta_misc(tap_dance_state_t *state, void *user_data) {
  if (state->count >= 2) {
    layer_on(MISC);
  } else {
    layer_on(SGTA);
    on_enter_shingeta_mode();
  }
}

// Tap Dance Definitions
tap_dance_action_t tap_dance_actions[] = {
    [TD_ESCRST] = ACTION_TAP_DANCE_FN(esc_reset),
    [TD_MODES] = ACTION_TAP_DANCE_FN(tgl_sgta_misc),
};

bool process_record_user(uint16_t keycode, keyrecord_t *record) {
  switch (keycode) {
    // for Shingeta input
    // ========================================
    case CS_SGKEY:
      shingeta_key(record, false);
      return false;
    case CS_SGKEY_S:
      shingeta_key(record, true);
      return false;
      // ========================================

      // to enable/disable layers
      // ========================================
    case CS_ON_SGTA:
      if (record->event.pressed) {
        layer_on(SGTA);
        on_enter_shingeta_mode();
        return false;
      }
      break;
    case CS_OFF_SGTA:
      if (record->event.pressed) {
        layer_off(SGTA);
        on_exit_shingeta_mode();
        return false;
      }
      break;
      // ========================================

#ifdef LUM_DEBUG_ENABLE
    case CS_SENDLYR:
      if (record->event.pressed) {
        send_layer();
        return false;
      }
#endif  // LUM_DEBUG_ENABLE
  }
  return true;
}

// Runs just one time when the keyboard initializes.
void matrix_init_user(void) {
  layer_clear();
  default_layer_set(1UL << INIT_DEFAULT_LAYER);

  // init variables in shingeta
  init_shingeta_mode();
}

// refrence point of time when current brightness wave is start
uint16_t led_time_wave_start = 0;
// time elapsed from led_time_wave_start
uint16_t led_time_elapsed = 0;

// setting LED brightness
static inline void set_led_by_layer_state(void) {
  ergodox_right_led_1_off();
  ergodox_right_led_2_off();
  ergodox_right_led_3_off();
  ergodox_led_all_set(LED_SOLID_STRENGTH);

  // set led expressing each mode
  if (IS_LAYER_ON_STATE(default_layer_state, QGML)) {
    ergodox_right_led_1_on();
  }
  if (IS_LAYER_ON(SGTA)) {
    ergodox_right_led_2_on();
  }
  if (IS_LAYER_ON(MISC)) {
    ergodox_right_led_3_on();
  }

  led_time_elapsed = timer_elapsed(led_time_wave_start);
  // reset timer(led) for period
  if (led_time_elapsed > LED_BLINK_WAVE_DURATION_MS) {
    led_time_wave_start = timer_read();
    led_time_elapsed = 0;
  }

  // blink led if shifted
  if (IS_SHIFTED) {
    // position that means 0:bottom, LED_BLINK_WAVE_DURATION_MS:top
    uint16_t position_in_wave;

    if (IS_LAYER_OFF(QWES)) {
      // when shifted mode except QWER mode
      position_in_wave =
          abs_diff(2 * led_time_elapsed, LED_BLINK_WAVE_DURATION_MS);
      ergodox_led_all_set(interior_division(
          (uint32_t)LED_BLINK_MIN_STRENGTH, (uint32_t)LED_BLINK_MAX_STRENGTH,
          position_in_wave, LED_BLINK_WAVE_DURATION_MS));
    } else {
      // when shifted in mode QWER
      ergodox_right_led_1_on();
      position_in_wave =
          abs_diff(2 * led_time_elapsed, LED_BLINK_WAVE_DURATION_MS);
      ergodox_led_all_set(
          interior_division((uint32_t)LED_WEAK_BLINK_MIN_STRENGTH,
                            (uint32_t)LED_WEAK_BLINK_MAX_STRENGTH,
                            position_in_wave, LED_BLINK_WAVE_DURATION_MS));
    }
  }

  if (IS_LAYER_ON(LYRS)) {
    // position that means 0:bottom, LED_BLINK_WAVE_DURATION_MS:top
    uint16_t position_in_wave =
        abs_diff(2 * led_time_elapsed, LED_BLINK_WAVE_DURATION_MS);
    ergodox_led_all_on();

    ergodox_led_all_set(interior_division(
        (uint32_t)LED_BLINK_MIN_STRENGTH, (uint32_t)LED_BLINK_MAX_STRENGTH,
        position_in_wave, LED_BLINK_WAVE_DURATION_MS));
  }
}

// Runs constantly in the background, in a loop.
void matrix_scan_user(void) { set_led_by_layer_state(); }
