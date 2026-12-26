// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#include "studio.h"
#include <string.h>

// Two alternating records leave a previous valid design after a partial write.
typedef struct {
    uint8_t design[ST_SIZE];
    uint16_t generation;
    uint16_t crc;
} studio_record_t;
_Static_assert(2 * sizeof(studio_record_t) <= EECONFIG_USER_DATA_SIZE, "Studio storage too small");

studio_live_t studio_live;
uint8_t studio_design[ST_SIZE] = {[ST_WIDTH] = 100};
static uint16_t studio_generation;
static bool studio_saved;
static uint8_t studio_pending[24], studio_token[4];
static uint32_t staged_at;
static bool staged;

static bool studio_valid_header(const uint8_t *d) {
    return d[ST_LEVEL] <= 100 && d[ST_SPEED] <= 100 && d[ST_PATTERN] <= 5 && d[ST_DIRECTION] <= 3 &&
           d[ST_WIDTH] > 0 && d[ST_WIDTH] <= 100 && d[ST_OVERLAY] <= 4 && d[ST_OPACITY] <= 100 &&
           d[ST_OVERLAY_SPEED] <= 100 && d[ST_BLEND] <= 2 && !(d[21] | d[22] | d[23]);
}

static bool studio_valid_mask(const uint8_t *d) {
    if (d[38] & 0x80)
        return false; // LEDs 0..118 only.
    for (int i = 39; i < ST_SIZE; ++i)
        if (d[i])
            return false;
    return true;
}

// CRC-16/CCITT over the payload and generation counter.
static uint16_t studio_crc(const studio_record_t *record) {
    uint16_t crc = 0xffff;
    const uint8_t *bytes = (const uint8_t *)record;
    for (unsigned i = 0; i < ST_SIZE + 2; ++i) {
        crc ^= bytes[i] << 8;
        for (int bit = 0; bit < 8; ++bit)
            crc = (crc << 1) ^ ((crc & 0x8000) ? 0x1021 : 0);
    }
    return crc;
}

static void studio_restore(void) {
    // Invalid or blank storage can never cause division by zero on manual mode selection.
    studio_saved = staged = false;
    studio_generation = 0;
    studio_live.opacity = 0;
    memset(studio_design, 0, ST_SIZE);
    studio_design[ST_WIDTH] = 100;
    studio_design[0] = studio_design[4] = studio_design[8] = 255;
    for (unsigned slot = 0; slot < 2; ++slot) {
        studio_record_t r;
        if (eeconfig_read_user_datablock(&r, slot * sizeof r, sizeof r) != sizeof r ||
            (r.generation & 1) != slot || r.crc != studio_crc(&r) || !studio_valid_header(r.design) ||
            !studio_valid_mask(r.design))
            continue;
        if (!studio_saved || (uint16_t)(r.generation - studio_generation) < 0x8000) {
            memcpy(studio_design, r.design, ST_SIZE);
            studio_generation = r.generation;
            studio_saved = true;
        }
    }
}

static bool studio_commit(studio_record_t *r) {
    if (!studio_saved || memcmp(studio_design, r->design, ST_SIZE)) {
        r->generation = studio_generation + 1;
        r->crc = studio_crc(r);
        unsigned offset = (r->generation & 1) * sizeof *r;
        studio_record_t check;
        if (eeconfig_update_user_datablock(r, offset, sizeof *r) != sizeof *r ||
            eeconfig_read_user_datablock(&check, offset, sizeof check) != sizeof check ||
            memcmp(&check, r, sizeof *r))
            return false;
        studio_generation = r->generation;
        memcpy(studio_design, r->design, ST_SIZE);
        studio_saved = true;
    }
    studio_live.opacity = 0;
    uint8_t speed = (studio_design[ST_SPEED] * 255 + 50) / 100;
    uint8_t level = (studio_design[ST_LEVEL] * 255 + 50) / 100;
    if (!rgb_matrix_is_enabled() || rgb_matrix_get_mode() != RGB_MATRIX_CUSTOM_STUDIO ||
        rgb_matrix_get_val() != level || rgb_matrix_get_speed() != speed) {
        rgb_matrix_enable_noeeprom();
        rgb_matrix_mode_noeeprom(RGB_MATRIX_CUSTOM_STUDIO);
        rgb_matrix_set_speed_noeeprom(speed);
        rgb_matrix_sethsv(0, 0, level);
        eeconfig_force_flush_rgb_matrix();
    }
    return true;
}

// Caller checks the 32-byte packet length. An ACK is sent only on success.
static bool studio_report(uint8_t *data) {
    uint32_t now = timer_read32();
    if (!memcmp(data, "G3A1", 4)) {
        staged = studio_valid_header(data + 4);
        if (!staged)
            return false;
        memcpy(studio_pending, data + 4, sizeof studio_pending);
        memcpy(studio_token, data + 28, sizeof studio_token);
        staged_at = now;
    } else if (!memcmp(data, "G3B1", 4)) {
        bool match = staged && now - staged_at <= 3000 && !memcmp(studio_token, data + 28, 4);
        staged = false;
        if (!match)
            return false;
        studio_record_t record;
        memcpy(record.design, studio_pending, 24);
        memcpy(record.design + 24, data + 4, 24);
        if (!studio_valid_mask(record.design) || !studio_commit(&record))
            return false;
    } else {
        if (!studio_saved || rgb_matrix_get_mode() != RGB_MATRIX_CUSTOM_STUDIO)
            return false;
        if (!memcmp(data, "Q3A1", 4) || !memcmp(data, "Q3B1", 4)) {
            memcpy(data + 4, studio_design + (data[2] == 'A' ? 0 : 24), 24);
            if (data[2] == 'A') {
                uint8_t level = rgb_matrix_is_enabled() ? rgb_matrix_get_val() : 0;
                studio_levels(data + 4, level, rgb_matrix_get_speed());
            }
            data[0] = 'R';
            return true;
        }
        if (memcmp(data, "G3L1", 4) || data[7] > 100 || !rgb_matrix_is_enabled())
            return false;
        memcpy(studio_live.rgb, data + 4, 3);
        studio_live.opacity = data[7];
        studio_live.received = now;
    }
    data[0] = 'A';
    return true;
}
