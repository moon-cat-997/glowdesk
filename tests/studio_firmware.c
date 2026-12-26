// SPDX-License-Identifier: GPL-2.0-or-later
// Host test. The QMK EEPROM, clock and RGB hardware are simulated.
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <math.h>

#define EECONFIG_USER_DATA_SIZE 128
#define RGB_MATRIX_CUSTOM_STUDIO 55
static uint8_t nvm[EECONFIG_USER_DATA_SIZE], mode, brightness, rate;
static uint32_t now;
static int writes, saves;
static bool torn;
static uint32_t timer_read32(void) { return now; }
static uint32_t eeconfig_read_user_datablock(void *p, uint32_t off, uint32_t size) {
    assert(off + size <= sizeof nvm);
    memcpy(p, nvm + off, size);
    return size;
}
static uint32_t eeconfig_update_user_datablock(const void *p, uint32_t off, uint32_t size) {
    assert(off + size <= sizeof nvm);
    ++writes;
    memcpy(nvm + off, p, torn ? size / 2 : size);
    return size;
}
static uint8_t rgb_matrix_get_mode(void) { return mode; }
static uint8_t rgb_matrix_get_val(void) { return brightness; }
static uint8_t rgb_matrix_get_speed(void) { return rate; }
static bool rgb_matrix_is_enabled(void) { return mode != 0; }
static void rgb_matrix_enable_noeeprom(void) {}
static void rgb_matrix_mode_noeeprom(uint8_t m) { mode = m; }
static void rgb_matrix_set_speed_noeeprom(uint8_t s) { rate = s; }
static void rgb_matrix_sethsv(uint8_t h, uint8_t s, uint8_t v) {
    assert(!h && !s);
    brightness = v;
}
static void eeconfig_force_flush_rgb_matrix(void) { ++saves; }
static uint8_t sqrt16(uint16_t v) { return sqrt(v); }

#include "../firmware/studio_hid.h"

static uint8_t design[48] = {
    255,      0, 0, 0, 255, 0, 0, 0, 255, 0, 0, 255, 100, 50, 0, 0, 100, 1, 100, 50, 0,
    [38] = 64 // Rightmost edge ID 118.
};
static uint8_t packet[32];
static bool report(const char *tag, uint8_t token) {
    memcpy(packet, tag, 4);
    memcpy(packet + 4, design + (tag[2] == 'B' ? 24 : 0), 24);
    memset(packet + 28, token, 4);
    bool result = studio_report(packet);
    if (result) {
        assert(packet[0] == (tag[0] == 'Q' ? 'R' : 'A'));
        assert(!memcmp(packet + 1, tag + 1, 3));
        assert(packet[31] == token);
    }
    return result;
}

int main(void) {
    studio_restore();
    assert(!report("Q3A1", 1));
    assert(!report("G3B1", 1));
    assert(report("G3A1", 1) && !report("G3B1", 2));
    assert(!report("G3B1", 1));
    assert(report("G3A1", 1));
    now += 10000;
    assert(!report("G3B1", 1));
    design[16] = 0;
    assert(!report("G3A1", 1));
    design[16] = 100;
    design[38] = 128;
    assert(report("G3A1", 1) && !report("G3B1", 1));
    design[38] = 64;
    for (unsigned i = 39; i < 48; ++i) {
        design[i] = 1;
        assert(report("G3A1", 1) && !report("G3B1", 1));
        design[i] = 0;
    }
    assert(!writes && !saves);
    assert(report("G3A1", 2) && report("G3B1", 2));
    assert(mode == RGB_MATRIX_CUSTOM_STUDIO && writes == 1 && saves == 1);
    assert(!report("G3B1", 2));
    assert(report("G3A1", 3) && report("G3B1", 3));
    assert(writes == 1 && saves == 1);
    memset(design, 0, sizeof design);
    studio_restore();
    assert(report("Q3A1", 3) && packet[4] == 255 && packet[20] == 100);
    memcpy(design, packet + 4, 24);
    assert(report("Q3B1", 4) && packet[18] == 64);
    memcpy(design + 24, packet + 4, 24);

    // QMK brightness and speed shortcuts override the last desktop values.
    brightness = 102;
    rate = 255;
    assert(report("Q3A1", 7) && packet[16] == 40 && packet[17] == 100);
    for (int value = 0; value <= 100; ++value) {
        brightness = rate = (value * 255 + 50) / 100;
        assert(report("Q3A1", 8) && packet[16] == value && packet[17] == value);
    }

    uint8_t out[3];
    studio_pixel(design, 0, 0, 117, 0, UINT16_MAX, out);
    assert(out[0] == 255 && !out[1] && !out[2]);
    studio_pixel(design, 0, 0, 118, 0, UINT16_MAX, out);
    assert(!out[0] && !out[1] && out[2] == 255);
    design[17] = 4;
    studio_pixel(design, 0, 0, 118, 0, 0, out);
    assert(out[2] == 255);
    studio_pixel(design, 0, 0, 118, 0, 1500, out);
    assert(out[0] == 255);
    assert(report("G3L1", 1));
    studio_pixel(design, 0, 0, 118, now, 0, out);
    assert(out[2] == 255); // opacity zero
    design[3] = 100;
    assert(report("G3L1", 1));
    studio_pixel(design, 0, 0, 118, now, 0, out);
    assert(out[0] == 255);
    studio_pixel(design, 0, 0, 118, now + 3000, 0, out);
    assert(out[2] == 255 && writes == 1 && saves == 1);

    torn = true;
    assert(report("G3A1", 4) && !report("G3B1", 4));
    studio_restore();
    assert(report("Q3A1", 4) && packet[7] == 0);
    torn = false;
    assert(report("G3A1", 4) && report("G3B1", 4));
    studio_restore();
    assert(report("Q3A1", 4) && packet[7] == 100);
    for (int i = 0; i < 119; ++i)
        for (int pattern = 0; pattern < 6; ++pattern)
            for (int blend = 0; blend < 3; ++blend) {
                design[14] = pattern;
                design[20] = blend;
                studio_pixel(design, i, i % 64, i, UINT32_MAX, 100, out);
            }
    puts("Firmware staging, restore, torn write, masks, live fade and rendering passed");
}
