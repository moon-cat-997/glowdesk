// SPDX-License-Identifier: GPL-2.0-or-later
RGB_MATRIX_EFFECT(AURORA)
RGB_MATRIX_EFFECT(EMBERS)
RGB_MATRIX_EFFECT(SONAR)
RGB_MATRIX_EFFECT(STARFIELD)
RGB_MATRIX_EFFECT(TIDELINE)
RGB_MATRIX_EFFECT(STUDIO)

#ifdef RGB_MATRIX_CUSTOM_EFFECT_IMPLS
#include "studio.h"

_Static_assert(RGB_MATRIX_LED_COUNT == 119, "Studio uses the GMMK 2 ANSI LED layout");

static bool STUDIO(effect_params_t *params) {
    RGB_MATRIX_USE_LIMITS(led_min, led_max);
    uint8_t frame[ST_SIZE];
    memcpy(frame, studio_design, sizeof frame);
    studio_levels(frame, rgb_matrix_get_val(), rgb_matrix_get_speed());
    if (timer_elapsed32(studio_live.received) >= 3000) studio_live.opacity = 0;
    for (uint8_t i = led_min; i < led_max; ++i) {
        RGB_MATRIX_TEST_LED_FLAGS();
        uint8_t rgb[3];
        uint16_t age = UINT16_MAX;
        if (studio_design[ST_OVERLAY] == 4) {
            for (int j = g_last_hit_tracker.count - 1; j >= 0; --j) {
                if (g_last_hit_tracker.index[j] == i) {
                    age = g_last_hit_tracker.tick[j];
                    break;
                }
            }
        }
        studio_pixel(frame, g_led_config.point[i].x, g_led_config.point[i].y,
                     i, g_rgb_timer, age, rgb);
        rgb_matrix_set_color(i, rgb[0], rgb[1], rgb[2]);
    }
    return rgb_matrix_check_finished_leds(led_max);
}

// Coordinates in QMK units (224 x 64). All phases wrap at 256.
static hsv_t glowdesk_math(hsv_t hsv, uint8_t i, uint8_t t) {
    uint8_t x = g_led_config.point[i].x, y = g_led_config.point[i].y;
    uint8_t seed = i * 137 + i * i * 19;
    uint8_t light = 255;
    switch (rgb_matrix_config.mode) {
        case RGB_MATRIX_CUSTOM_AURORA: {
            uint8_t fold = sin8(x + t + sin8(y * 3 - t) / 2);
            hsv.h += scale8(fold, 64);
            light = 65 + scale8(sin8(2 * x - t + y + fold / 2), 190);
            break;
        }
        case RGB_MATRIX_CUSTOM_EMBERS: {
            uint8_t spark = sin8(t * (2 + i % 3) + seed);
            hsv.h += scale8(spark, 23);
            light = 22 + scale8(scale8(spark, spark), 233);
            break;
        }
        case RGB_MATRIX_CUSTOM_SONAR: {
            int16_t dx = x - 112, dy = 2 * (y - 32);
            uint8_t phase = sqrt16(dx * dx + dy * dy) * 2 - t;
            light = 12 + qsub8(243, qadd8(phase, phase));
            break;
        }
        case RGB_MATRIX_CUSTOM_STARFIELD: {
            uint8_t peak = qsub8(sin8(seed + (1 + i % 4) * t), 220);
            hsv.s = qsub8(hsv.s, peak * 6);
            light = 9 + peak * 7;
            break;
        }
        case RGB_MATRIX_CUSTOM_TIDELINE: {
            uint8_t crest = sin8(x - t + y * 2);
            hsv.h += scale8(crest, 32);
            light = 36 + scale8(crest, 219);
            break;
        }
    }
    hsv.v = scale8(hsv.v, light);
    return hsv;
}

static bool AURORA(effect_params_t *p) { return effect_runner_i(p, glowdesk_math); }
static bool EMBERS(effect_params_t *p) { return effect_runner_i(p, glowdesk_math); }
static bool SONAR(effect_params_t *p) { return effect_runner_i(p, glowdesk_math); }
static bool STARFIELD(effect_params_t *p) { return effect_runner_i(p, glowdesk_math); }
static bool TIDELINE(effect_params_t *p) { return effect_runner_i(p, glowdesk_math); }
#endif
