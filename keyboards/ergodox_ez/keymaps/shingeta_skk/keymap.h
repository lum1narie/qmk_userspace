#pragma once

#include "quantum.h"

#include "keymap_japanese.h"

#define BASE 0 // default layer
#define SYMB 1 // symbols
#define MDIA 2 // media keys
#define SGTA 3 // shingeta layer
#define SGTS 4 // shingeta(shifted) layer

#define NO_ACTION_MACRO
#define NO_ACTION_FUNCTION
#define FORCE_NKRO

enum custom_keycodes {
#ifdef ORYX_CONFIGURATOR
  EPRM = EZ_SAFE_RANGE,
#else
  EPRM = SAFE_RANGE,
#endif
  SGTA_TEST,
  RGB_SLD,
  CS_SGKEY,
  CS_SGKEY_S,
};
