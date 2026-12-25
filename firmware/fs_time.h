/* fs_time.h - Copyright (C) 2026 Keven Crick. SPDX-License-Identifier: GPL-3.0-only
 * 64-bit CPU cycle count. One caller context; call at least once per 2^32 cycles (17.9 s at 240 MHz). The main task
 * never idles, so the counter never stops in WFI. */
#pragma once
#include <stdint.h>
#include "esp_cpu.h"
extern uint64_t fs_hi;
extern uint32_t fs_lo;
static inline __attribute__((always_inline)) uint64_t fs_now(void) {
    const uint32_t c = esp_cpu_get_cycle_count();
    if (c < fs_lo) fs_hi += 1ull << 32;
    fs_lo = c;
    return fs_hi | c;
}
