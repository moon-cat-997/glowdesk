// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <stdbool.h>
#include <stdint.h>

// Fixed 48-byte wire format, never executable code.
enum {
    ST_LEVEL = 12,
    ST_SPEED,
    ST_PATTERN,
    ST_DIRECTION,
    ST_WIDTH,
    ST_OVERLAY,
    ST_OPACITY,
    ST_OVERLAY_SPEED,
    ST_BLEND,
    ST_MASK = 24,
    ST_SIZE = 48
};
typedef struct {
    uint8_t rgb[3], opacity;
    uint32_t received;
} studio_live_t;
extern studio_live_t studio_live;
extern uint8_t studio_design[ST_SIZE];

// RGB matrix settings also reflect Fn brightness/speed adjustments.
static inline void studio_levels(uint8_t *d, uint8_t level, uint8_t speed) {
    d[ST_LEVEL] = (level * 100 + 127) / 255;
    d[ST_SPEED] = (speed * 100 + 127) / 255;
}

// The clock wraps after an integer number of cycles even at maximum speed.
static inline uint8_t studio_time(uint32_t now, uint8_t speed) {
    return (now % 128000u) * (speed + 10) / 500;
}

static inline uint8_t studio_triangle(uint8_t t) { return 2 * (t < 128 ? t : 255 - t); }

static inline uint8_t studio_spark(uint8_t t) {
    uint8_t level = studio_triangle(t);
    if (level == 254)
        return 255;
    return level > 222 ? (level - 222) * 8 : 0;
}

static inline uint8_t studio_mix(uint8_t a, uint8_t b, uint8_t weight) {
    return (a * (255 - weight) + b * weight) / 255;
}

static inline void studio_pixel(const uint8_t *d, uint8_t x, uint8_t y, uint8_t led, uint32_t now,
                                uint16_t key_age, uint8_t out[3]) {
    uint8_t t = studio_time(now, d[ST_SPEED]);
    uint8_t seed = led * 137 + led * led * 19;
    uint16_t axis = d[ST_DIRECTION] < 2 ? x : y * 3;
    if (d[ST_DIRECTION] == 1)
        axis = 224 - x;
    if (d[ST_DIRECTION] == 3)
        axis = (64 - y) * 3;
    uint8_t phase = axis * 100 / d[ST_WIDTH];
    uint8_t intensity = 255;
    switch (d[ST_PATTERN]) {
    case 1:
        phase -= t;
        break; // Wave
    case 2:    // Rain
        phase += (d[ST_DIRECTION] < 2 ? y : x) * 37 - t;
        intensity = 255 - phase;
        break;
    case 3: { // Rings
        int dx = x - 112, dy = 2 * (y - 32);
        phase = sqrt16(dx * dx + dy * dy) * 100 / d[ST_WIDTH] - t;
        break;
    }
    case 4:
        phase = t;
        intensity = studio_triangle(t);
        break;
    case 5:
        phase = t + seed;
        intensity = studio_spark(phase);
        break;
    }

    uint8_t alpha = 0;
    if (d[ST_MASK + led / 8] & (1u << (led % 8))) {
        uint8_t u = studio_time(now, d[ST_OVERLAY_SPEED]);
        switch (d[ST_OVERLAY]) {
        case 1:
            alpha = 255;
            break;
        case 2:
            alpha = studio_triangle(u);
            break;
        case 3:
            alpha = studio_spark(u + seed);
            break;
        case 4: {
            int fade = 2500 - 20 * d[ST_OVERLAY_SPEED];
            if (key_age < fade)
                alpha = 255 - 255 * key_age / fade;
            break;
        }
        }
        alpha = (alpha * d[ST_OPACITY]) / 100;
    }

    uint32_t age = now - studio_live.received;
    unsigned live = age >= 3000 ? 0 : studio_live.opacity * 255 / 100;
    if (age > 2000 && age < 3000)
        live = live * (3000 - age) / 1000;
    unsigned a = 3 * (phase * 3 / 256), b = (a + 3) % 9;
    unsigned frac = (phase * 3) % 256;
    for (int c = 0; c < 3; ++c) {
        unsigned base = (d[a + c] * (256 - frac) + d[b + c] * frac) / 256;
        base = base * intensity / 255;
        uint8_t accent = d[9 + c];
        unsigned top = accent * alpha / 255;
        unsigned value;
        switch (d[ST_BLEND]) {
        case 1:
            value = base + top;
            if (value > 255)
                value = 255;
            break;
        case 2:
            value = base + (255 - base) * top / 255;
            break;
        default:
            value = studio_mix(base, accent, alpha);
            break;
        }
        value = studio_mix(value, studio_live.rgb[c], live);
        out[c] = (value * d[ST_LEVEL] + 50) / 100;
    }
}
