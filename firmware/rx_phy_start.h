/* rx_phy_start.h - powers, clocks and calibrates the PHY without the Wi-Fi driver, for reception only: no esp_wifi_init(), no MAC task, no network stack in the image,
 * so there is nothing that could send a frame. esp_phy_enable() is the PHY library's own entry point; it loads or runs the vendor's analog calibration and returns.
 * Copyright (C) 2026 Keven Crick. SPDX-License-Identifier: GPL-3.0-only */
#pragma once
#include "esp_phy_init.h"
#include "esp_private/esp_modem_clock.h"
#include "esp_private/periph_ctrl.h"
extern void esp_wifi_power_domain_on(void);
extern void chip_v7_set_chan(unsigned, unsigned);
#if CONFIG_IDF_TARGET_ESP32C6
#define RADIO_FE 0x600a0910u
#elif CONFIG_IDF_TARGET_ESP32S3
#define RADIO_FE 0x60006110u
#elif CONFIG_IDF_TARGET_ESP32
#define RADIO_FE 0x600060a0u
#endif
/* Normally the Wi-Fi MAC tells the front end when to receive. Without it the receiver is switched on by the force field [9:8]. */
static inline void radio_rx_on(void) { *(volatile uint32_t *)RADIO_FE |= 0x300u; }
static inline void radio_set_channel1(void) { chip_v7_set_chan(1, 0); }
static void radio_start(void) {
    esp_wifi_power_domain_on();
    wifi_module_enable();
    phy_module_enable();                                                             /* held for good: esp_phy_enable() drops its own reference */
    esp_phy_enable(PHY_MODEM_WIFI);
    phy_wifi_enable_set(1);                                                          /* one bit (C6: 0x600a981c bit 1): the gain path obeys the Wi-Fi baseband */
    radio_set_channel1();
}
