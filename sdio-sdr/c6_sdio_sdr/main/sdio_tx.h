/* sdio_tx.h: SDIO slave without driver, task or interrupt. One frame is offered at a time; the CPU only looks at a status bit.
 * Public ESP-IDF register layer only (hal/sdio_slave_ll.h). The order of register writes is that of ESP-IDF's own sdio_slave_hal.c.
 * A DMA descriptor holds at most 16,383 bytes (14-bit field), so a 16,384-byte frame uses two linked descriptors of 8,192.
 * Copyright (C) 2026 Keven Crick. SPDX-License-Identifier: GPL-3.0-only */
#pragma once
#include "driver/gpio.h"
#include "esp_attr.h"
#include "esp_private/gpio.h"
#include "esp_private/periph_ctrl.h"
#include "hal/sdio_slave_ll.h"
#include "soc/sdio_slave_pins.h"
#include "c6sdr_proto.h"

_Static_assert(C6SDR_FRAME_BYTES / 2 <= SDIO_SLAVE_LL_DMA_DESC_MAX_BUF_SIZE, "descriptor length");
static DMA_ATTR sdio_slave_ll_desc_t sdio_desc[2];
static uint32_t sdio_total, sdio_token; /* bytes offered so far; last resync number seen */

static void sdio_init(void) {
    static const uint8_t pin[6] = {SDIO_SLAVE_SLOT0_IOMUX_PIN_NUM_CLK, SDIO_SLAVE_SLOT0_IOMUX_PIN_NUM_CMD, SDIO_SLAVE_SLOT0_IOMUX_PIN_NUM_D0,
                                   SDIO_SLAVE_SLOT0_IOMUX_PIN_NUM_D1,  SDIO_SLAVE_SLOT0_IOMUX_PIN_NUM_D2,  SDIO_SLAVE_SLOT0_IOMUX_PIN_NUM_D3};
    for (int i = 0; i < 6; i++) { /* pull-ups are the resistors on the wires */
        gpio_input_enable(pin[i]);
        gpio_func_sel(pin[i], SDIO_SLAVE_SLOT0_FUNC);
        gpio_set_drive_capability(pin[i], GPIO_DRIVE_CAP_3);
        gpio_pulldown_dis(pin[i]);
    }
    PERIPH_RCC_ATOMIC() {
        sdio_slave_ll_enable_bus_clock(true);
        sdio_slave_ll_reset_register();
    }
    sdio_slave_ll_init(&SLC);
    sdio_slave_ll_enable_hs(&HINF, true);
    sdio_slave_ll_set_timing(&HOST, SDIO_SLAVE_TIMING_PSEND_PSAMPLE);
    sdio_slave_ll_send_reset(&SLC);
    sdio_slave_ll_send_write_len(&SLC, 0);
    HOST.conf_w0.val = 0;
    HOST.conf_w1.val = 0;
    HOST.conf_w2.val = 0;
    sdio_slave_ll_set_ioready(&HINF, true);
}
static inline __attribute__((always_inline)) void sdio_send(const uint32_t *frame) {
    for (int i = 0; i < 2; i++) {
        sdio_slave_ll_desc_t *d = &sdio_desc[i];
        d->buf = (const uint8_t *)frame + i * (C6SDR_FRAME_BYTES / 2);
        d->empty = i ? 0 : (uint32_t)(uintptr_t)&sdio_desc[1];
        *(volatile uint32_t *)d = (uint32_t)(C6SDR_FRAME_BYTES / 2) | (uint32_t)(C6SDR_FRAME_BYTES / 2) << 14 | (uint32_t)i << 30 | 1u << 31; /* size, length, end of frame, owner = DMA */
    }
    __asm__ volatile("fence rw,rw" ::: "memory");
    sdio_slave_ll_send_stop(&SLC);
    sdio_slave_ll_send_reset(&SLC);
    sdio_slave_ll_send_intr_clr(&SLC);
    sdio_slave_ll_send_start(&SLC, &sdio_desc[0]);
    sdio_total = (sdio_total + C6SDR_FRAME_BYTES) & C6SDR_LEN_MASK;
    sdio_slave_ll_send_write_len(&SLC, sdio_total); /* from here on the host sees the frame */
}
static inline __attribute__((always_inline)) bool sdio_done(void) { return SLC.slc0int_raw.slc0_rx_eof_int_raw; }
static inline __attribute__((always_inline)) void sdio_abort(void) {
    sdio_slave_ll_send_stop(&SLC);
    sdio_slave_ll_send_reset(&SLC);
    sdio_slave_ll_send_intr_clr(&SLC);
}
static inline __attribute__((always_inline)) bool sdio_resync_wanted(void) { return HOST.conf_w0.val != sdio_token; }
static inline __attribute__((always_inline)) void sdio_resync_done(void) {
    sdio_token = HOST.conf_w0.val;
    HOST.conf_w2.val = sdio_total;
    HOST.conf_w1.val = sdio_token;
}

#define TX_SEND(f)         sdio_send(f)
#define TX_DONE()          sdio_done()
#define TX_ABORT()         sdio_abort()
#define TX_RESYNC_WANTED() sdio_resync_wanted()
#define TX_RESYNC_DONE()   sdio_resync_done()
