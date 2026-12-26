#pragma once

// QMK's integer HSV conversion gives #FF69B3 at full brightness.
#define RGB_MATRIX_DEFAULT_MODE RGB_MATRIX_SOLID_COLOR
#define RGB_MATRIX_DEFAULT_HUE 234
#define RGB_MATRIX_DEFAULT_SAT 149

// Distinguish the Glowdesk endpoint from standard QMK, VIA and stock HID.
#define RAW_USAGE_ID 0x49

// Two independently checked 52-byte Studio records in QMK's user block.
#define EECONFIG_USER_DATA_SIZE 128
#define EECONFIG_USER_DATA_VERSION 0x47445331
