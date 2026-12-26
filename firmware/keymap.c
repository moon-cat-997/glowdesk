/* Copyright 2021 Glorious, LLC <salman@pcgamingrace.com>
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 2 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with this program.  If not, see <http://www.gnu.org/licenses/>.
 */

#include QMK_KEYBOARD_H

// Each layer gets a name for readability, which is then used in the keymap matrix below.
// The underscores don't mean anything - you can have a layer called STUFF or any other name.
enum custom_layers {
    _BL,
    _FL,
};

const uint16_t PROGMEM keymaps[][MATRIX_ROWS][MATRIX_COLS] = {
  /* Keymap _BL: Base Layer (Default Layer)
   */
[_BL] = LAYOUT(
  QK_GESC,  KC_F1,    KC_F2,    KC_F3,    KC_F4,    KC_F5,    KC_F6,    KC_F7,    KC_F8,    KC_F9,    KC_F10,   KC_F11,   KC_F12,   KC_PSCR,  KC_DEL,   KC_INS,   KC_PGUP,  KC_PGDN,
  KC_GRV,   KC_1,     KC_2,     KC_3,     KC_4,     KC_5,     KC_6,     KC_7,     KC_8,     KC_9,     KC_0,     KC_MINS,  KC_EQL,   KC_BSPC,  KC_NUM,   KC_PSLS,  KC_PAST,  KC_PMNS,
  KC_TAB,   KC_Q,     KC_W,     KC_E,     KC_R,     KC_T,     KC_Y,     KC_U,     KC_I,     KC_O,     KC_P,     KC_LBRC,  KC_RBRC,  KC_BSLS,  KC_P7,    KC_P8,    KC_P9,    KC_PPLS,
  KC_CAPS,  KC_A,     KC_S,     KC_D,     KC_F,     KC_G,     KC_H,     KC_J,     KC_K,     KC_L,     KC_SCLN,  KC_QUOT,            KC_ENT,   KC_P4,    KC_P5,    KC_P6,
  KC_LSFT,  KC_Z,     KC_X,     KC_C,     KC_V,     KC_B,     KC_N,     KC_M,     KC_COMM,  KC_DOT,   KC_SLSH,  KC_RSFT,  KC_UP,    KC_P1,    KC_P2,    KC_P3,    KC_PENT,
  KC_LCTL,  KC_LGUI,  KC_LALT,                      KC_SPC,                                 KC_RALT,  MO(_FL),  KC_RCTL,  KC_LEFT,  KC_DOWN,  KC_RGHT,  KC_P0,    KC_PDOT),

  /* Keymap _FL: Function Layer
   */
[_FL] = LAYOUT(
  QK_BOOT,  KC_MYCM,  KC_WHOM,  KC_CALC,  KC_MSEL,  KC_MPRV,  KC_MRWD,  KC_MPLY,  KC_MSTP,  KC_MUTE,  KC_VOLD,  KC_VOLU,  _______,   _______,  _______,  _______,  _______,  _______,
  _______,  _______,  _______,  _______,  _______,  _______,  _______,  _______,  _______,  _______,  _______,  _______,  _______,   _______,  _______,  _______,  _______,  _______,
  _______,  _______,  _______,  _______,  _______,  _______,  _______,  _______,  _______,  _______,  _______,  _______,  _______,   _______,  _______,  _______,  _______,  _______,
  _______,  _______,  _______,  _______,  _______,  _______,  _______,  _______,  _______,  _______,  _______,  _______,  _______,             _______,  _______,  _______,
  _______,  RM_HUEU,  RM_HUED,  RM_SPDD,  RM_SPDU,  _______,  _______,  _______,  _______,  _______,  _______,  _______,  RM_VALU,   _______,  _______,  _______,  _______,
  _______,  UC_WIN,   _______,                      _______,                                _______,  _______,  _______,  RM_PREV,   RM_VALD,  RM_NEXT,  _______,  _______)
};

#include "raw_hid.h"
#include <string.h>
#include <lib/lib8tion/lib8tion.h>
#include "studio_hid.h"

void keyboard_post_init_user(void) {
    studio_restore();
    if (!studio_saved && rgb_matrix_get_mode() == RGB_MATRIX_CUSTOM_STUDIO) {
        rgb_matrix_mode_noeeprom(RGB_MATRIX_SOLID_COLOR);
    }
}

// Index zero represents a QMK mode outside the Glowdesk effect library.
static const uint8_t effects[] = {
    0,
    [1] = RGB_MATRIX_SOLID_COLOR,
    [2] = RGB_MATRIX_BREATHING,
    [3] = RGB_MATRIX_CYCLE_LEFT_RIGHT,
    [4] = RGB_MATRIX_CYCLE_ALL,
    [5] = RGB_MATRIX_CYCLE_SPIRAL,
    [6] = RGB_MATRIX_SOLID_MULTISPLASH,
    [7] = RGB_MATRIX_CUSTOM_AURORA,
    [8] = RGB_MATRIX_CUSTOM_EMBERS,
    [9] = RGB_MATRIX_CUSTOM_SONAR,
    [10] = RGB_MATRIX_CUSTOM_STARFIELD,
    [11] = RGB_MATRIX_CUSTOM_TIDELINE,
    [12] = RGB_MATRIX_CUSTOM_STUDIO,
};

void raw_hid_receive(uint8_t *data, uint8_t length) {
    if (length != 32) return;

    // Only return lighting parameters and the caller's nonce. Never write EEPROM here.
    if (memcmp(data, "GLQ1", 4) == 0) {
        memcpy(data, "GLR1", 4);
        data[4] = 0;
        for (uint8_t i = 1; i < sizeof(effects); ++i) {
            if (i == 12 && !studio_saved) continue;
            if (effects[i] == rgb_matrix_get_mode()) data[4] = i;
        }
        data[5] = rgb_matrix_get_hue();
        data[6] = rgb_matrix_get_sat();
        data[7] = rgb_matrix_is_enabled() ? rgb_matrix_get_val() : 0;
        data[8] = rgb_matrix_get_speed();
        raw_hid_send(data, length);
        return;
    }
    if (memcmp(data, "GLW1", 4) != 0) {
        if (studio_report(data)) raw_hid_send(data, length);
        return;
    }
    // A legacy command cannot activate Studio without a complete design.
    staged = false;
    if (!data[4] || data[4] >= 12) return;
    studio_live.opacity = 0;
    uint8_t effect = effects[data[4]];
    rgb_matrix_enable_noeeprom();
    rgb_matrix_mode_noeeprom(effect);
    rgb_matrix_set_speed_noeeprom(data[8]);
    rgb_matrix_sethsv(data[5], data[6], data[7]);
    eeconfig_force_flush_rgb_matrix();
    memcpy(data, "ACK1", 4);
    raw_hid_send(data, length);
}
