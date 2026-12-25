/* c6_sdio_sdr: receive-only software radio on a Seeed XIAO ESP32-C6. 16 MS/s from the radio, 2 MS/s without a gap to an SDIO host.
 *
 * Commands over USB, one per line:
 *   ID                 chip, buffers, settings
 *   TXAUDIT            proof of silence: Wi-Fi mode, calibration tones at start-up, tones refused since
 *   MODE COUNTER       a 32-bit number pattern as fast as the host reads (link test, radio stopped)
 *   MODE IQ2M 4        2 MS/s, 4+4 bits, 2 MB/s
 *   MODE IQ2M 8        2 MS/s, 8+8 bits, 4 MB/s
 *   FREQ mhz           1950 to 2850
 *   GAIN index         fixed receiver gain, 0 to the calibrated maximum (79 on this board)
 *   SCALE n | AUTO     step of the 4-bit samples in 1/32 ADC step; AUTO is half the quiet noise
 *   RUN [seconds]      stream; 0 or nothing means until any byte arrives. Ends with one line of JSON
 *   STOP               ends a run, as any other byte does
 *
 * It sends nothing. Wi-Fi runs in null mode as a listener, no interface exists, no transmit function is called, the transmit path is powered down after every retune, and the
 * PHY library's tone generator is refused after start-up. The library may calibrate itself once at start, as in every ESP-IDF image that uses the radio.
 * Radio registers used: the sample dump engine, the manual gain word, the receive LO divider. The facts about the dump engine and the divider were published by
 * Florian Euchner / ESPARGOS in esp-sdr (GPL-3.0, commit 3ab3b65b), which made this possible.
 * Copyright (C) 2026 Keven Crick. SPDX-License-Identifier: GPL-3.0-only */
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "driver/gpio.h"
#include "esp_cpu.h"
#include "esp_err.h"
#include "esp_event.h"
#include "esp_heap_caps.h"
#include "esp_random.h"
#include "esp_rom_sys.h"
#include "esp_timer.h"
#include "esp_wifi.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "hal/modem_lpcon_ll.h"
#include "hal/modem_syscon_ll.h"
#include "hal/usb_serial_jtag_ll.h"
#include "heap_memory_layout.h"
#include "nvs_flash.h"
#include "soc/soc.h"
#include "sdio_tx.h"

#define VERSION "c6_sdio_sdr r1"
#define BANK0   0x40820000u
SOC_RESERVE_MEMORY_REGION(BANK0, BANK0 + 0x40000, sample_ring);

/* ---- dump engine ---- */
#define R_CTRL   0x600a9004u /* 31 run, 17 circular, 16..15 rate (3 = 16 MS/s), 14..0 count */
#define R_INDEX  0x600a9008u /* 18..15 source, 13..0 write index */
#define R_LANES  0x600a9014u
#define R_OWNER  0x60095004u /* bit 9: bank 0 belongs to the engine, bit 10: bank 1 */
#define CTRL_16M (1u << 17 | RING | 3u << 15)
#define CTRL_RUN (1u << 31)
#define LANES    (0u | 1u << 6 | 2u << 12 | 6u << 18) /* I and Q in bits 19..0, low nibble of the gain in 23..20; lane 6 is constant 0 */
#define CPW      10u         /* CPU cycles per ring word */

static uint32_t owner_idle;
static inline __attribute__((always_inline)) uint32_t *bank_ptr(uint32_t b) { return (uint32_t *)(BANK0 + b * 0x20000u); }
static inline __attribute__((always_inline)) void bank_select(uint32_t mask) {
    REG_WRITE(R_OWNER, (owner_idle & ~0x10f00u) | mask << 9);
    __asm__ volatile("fence rw,rw" ::: "memory");
    (void)REG_READ(R_OWNER);
}
static inline __attribute__((always_inline)) void wait_cycles(uint32_t n) {
    const uint32_t t = esp_cpu_get_cycle_count();
    while (esp_cpu_get_cycle_count() - t < n) {}
}
#define HW_HOT             IRAM_ATTR __attribute__((noinline))
#define HW_INDEX()         (REG_READ(R_INDEX) & (RING - 1u))
#define HW_BANK(b)         bank_ptr(b)
#define HW_SELECT(b)       bank_select(1u << (b))
#define HW_WAIT_WORDS(n)   wait_cycles((n) * CPW)
#define HW_ENGINE_START()  engine_start()
#define HW_ENGINE_STOP()   engine_stop()
#define HW_TIME_US()       esp_timer_get_time()
#define HW_KEY()           key_pressed()
static void engine_stop(void);
static uint32_t engine_start(void);
static inline bool key_pressed(void) { return usb_serial_jtag_ll_rxfifo_data_available(); }
#include "stream_core.h"

static HW_HOT void engine_stop(void) {
    REG_WRITE(R_CTRL, 0);
    bank_select(0);
}
static HW_HOT uint32_t engine_start(void) { /* both banks full of markers, engine into bank 0; returns its index */
    REG_WRITE(R_CTRL, 0);
    bank_select(0);
    for (uint32_t b = 0; b < 2; b++)
        for (uint32_t i = 0; i < RING; i++) bank_ptr(b)[i] = MARK;
    REG_WRITE(0x600a9804u, 0xffffffffu); /* clocks of the dump path, as the vendor's test library sets them */
    REG_WRITE(0x600a9814u, 0x7ffffu);
    REG_WRITE(0x600a980cu, 0xffffffffu);
    REG_WRITE(R_LANES, (REG_READ(R_LANES) & ~0x01ffffffu) | LANES);
    REG_WRITE(R_INDEX, (REG_READ(R_INDEX) & ~0x00078000u) | 15u << 15);
    REG_CLR_BIT(0x600a20b4u, 1);
    REG_WRITE(R_CTRL, CTRL_16M | 1u << 18);
    REG_WRITE(R_CTRL, CTRL_16M);
    bank_select(1);
    REG_WRITE(R_CTRL, CTRL_16M | CTRL_RUN);
    return HW_INDEX();
}

/* ---- radio, receive only ---- */
extern void ram_stop_tx_tone(unsigned);
extern void pbus_workmode(void);
extern void rom_pbus_xpd_tx_off(void);
extern void ram_pbus_xpd_rx_on(unsigned);
extern void set_rxclk_en(unsigned);
extern void phy_set_freq(unsigned, int);
extern unsigned rom_chip_i2c_readReg(unsigned, unsigned, unsigned);
extern void rom_chip_i2c_writeReg(unsigned, unsigned, unsigned, unsigned);
#define R_GAIN 0x600a702cu /* 31..24 index, 23 force, 14..8 highest calibrated index */

static uint32_t tone_boot, tone_refused;
static bool booted;
int __real_ram_start_tx_tone_step(int, int, int, int, int, int);
int __wrap_ram_start_tx_tone_step(int a, int b, int c, int d, int e, int f);
int __wrap_ram_start_tx_tone_step(int a, int b, int c, int d, int e, int f) {
    if (booted) { tone_refused++; return 0; }
    tone_boot++;
    return __real_ram_start_tx_tone_step(a, b, c, d, e, f);
}

static unsigned freq_mhz = 2437, gain = 70, scale, mode = C6SDR_IQ4;
static unsigned gain_max(void) { return REG_READ(R_GAIN) >> 8 & 127u; }
static void lo_divider(bool on) { /* on: the LO runs at 6/5 of the frequency, needed from 1842 to 2209 MHz */
    const unsigned old = rom_chip_i2c_readReg(0x62, 1, 16), v = (old & ~8u) | (on ? 8u : 0u);
    if (v != old) rom_chip_i2c_writeReg(0x62, 1, 16, v);
}
static void radio_tune(void) {
    const bool channel = freq_mhz >= 2412 && freq_mhz <= 2472 && (freq_mhz - 2412) % 5 == 0, div = freq_mhz < 2210;
    lo_divider(false);             /* the library calibrates on a Wi-Fi channel first */
    ESP_ERROR_CHECK(esp_wifi_set_channel(channel ? (freq_mhz - 2407) / 5 : 1, WIFI_SECOND_CHAN_NONE));
    if (!channel) {
        const unsigned khz = freq_mhz * (div ? 1200u : 1000u);
        phy_set_freq(khz / 1000u, (int)(khz % 1000u));
    }
    ram_stop_tx_tone(1);
    pbus_workmode();
    rom_pbus_xpd_tx_off();
    ram_pbus_xpd_rx_on(1);
    set_rxclk_en(1);
    if (gain > gain_max()) gain = gain_max();
    REG_WRITE(R_GAIN, (REG_READ(R_GAIN) & 0x00ffffffu) | gain << 24);
    REG_CLR_BIT(R_GAIN, 1u << 23);
    esp_rom_delay_us(2);
    REG_SET_BIT(R_GAIN, 1u << 23);
    lo_divider(div);
    esp_rom_delay_us(3000);
}
static void radio_init(void) {
    /* A USB or EN reset leaves the modem as the last image set it. After an 802.15.4 image the gain would have no effect. */
    modem_syscon_ll_reset_all(&MODEM_SYSCON);
    modem_lpcon_ll_reset_all(&MODEM_LPCON);
    /* XIAO ESP32-C6: GPIO3 low powers the antenna switch, GPIO14 low selects the board antenna */
    const gpio_config_t g = {.pin_bit_mask = 1ull << 3 | 1ull << 14, .mode = GPIO_MODE_OUTPUT};
    gpio_set_level(3, 0);
    gpio_set_level(14, 0);
    ESP_ERROR_CHECK(gpio_config(&g));
    esp_err_t e = nvs_flash_init();
    if (e == ESP_ERR_NVS_NO_FREE_PAGES || e == ESP_ERR_NVS_NEW_VERSION_FOUND) { ESP_ERROR_CHECK(nvs_flash_erase()); e = nvs_flash_init(); }
    ESP_ERROR_CHECK(e);
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    const wifi_init_config_t w = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&w));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_NULL));
    ESP_ERROR_CHECK(esp_wifi_start());
    ESP_ERROR_CHECK(esp_wifi_set_ps(WIFI_PS_NONE));
    ESP_ERROR_CHECK(esp_wifi_set_promiscuous(true)); /* powers the receive path */
    booted = true;                                   /* no calibration tone from here on */
    radio_tune();
}

/* ---- measurement before a run ---- */
typedef struct { uint32_t gain12; int32_t dc_i, dc_q, sigma; } level_t; /* 1/32 ADC step; sigma per component of the quieter snapshots */
static int cmp_f(const void *a, const void *b) { const float x = *(const float *)a, y = *(const float *)b; return (x > y) - (x < y); }
static bool measure(level_t *l) {
    enum { SNAPS = 32, WORDS = 8192 };
    static float var[SNAPS];
    double si = 0, sq = 0;
    uint32_t n = 0;
    for (int k = 0; k < SNAPS; k++) {
        const unsigned irq = portSET_INTERRUPT_MASK_FROM_ISR();
        const uint32_t s0 = engine_start();
        wait_cycles((WORDS + 512u) * CPW);
        engine_stop();
        portCLEAR_INTERRUPT_MASK_FROM_ISR(irq);
        uint32_t at = (s0 + 2u * GROUP) & MASK & ~(GROUP - 1u);
        const uint32_t *b = bank_ptr(0);
        if (b[at] == MARK || b[(at + WORDS - 1u) & MASK] == MARK) return false;
        box2tri_state_t st = {.gain12 = b[at] >> 20};
        l->gain12 = st.gain12;
        int32_t i1 = 0, q1 = 0;
        int64_t p = 0;
        uint32_t m = 0;
        for (uint32_t left = WORDS; left;) {
            uint32_t c = left < STEP ? left : STEP;
            if (c > RING - at) c = RING - at;
            box2tri_r8(b + at, kout, c / DECIM, &st);
            for (uint32_t j = left == WORDS ? 4u : 0u; j < c / DECIM; j++, m++) { /* the first outputs still contain the empty filter */
                const int32_t i = (int16_t)kout[j], v = (int32_t)kout[j] >> 16;
                i1 += i;
                q1 += v;
                p += i * i + v * v;
            }
            at = (at + c) & MASK;
            left -= c;
        }
        if (st.gain_bad) return false;
        const float mi = (float)i1 / (float)m, mq = (float)q1 / (float)m;
        var[k] = ((float)p / (float)m - mi * mi - mq * mq) / 2.0f;
        si += i1;
        sq += q1;
        n += m;
        vTaskDelay(1);
    }
    qsort(var, SNAPS, sizeof var[0], cmp_f);
    l->dc_i = (int32_t)(si / n);
    l->dc_q = (int32_t)(sq / n);
    uint32_t s = 1;
    while ((float)(s * s) < var[SNAPS / 4]) s++;
    l->sigma = (int32_t)s;
    return true;
}

/* ---- runs ---- */
static void run(unsigned seconds) {
    level_t l = {0};
    unsigned step = 0;
    if (mode != C6SDR_COUNTER) {
        radio_tune();
        if (!measure(&l)) { printf("ERR no samples or unsteady gain\n"); return; }
        step = mode == C6SDR_IQ8 ? 128u : scale ? scale : l.sigma / 2 < 16 ? 16u : (unsigned)l.sigma / 2;
        if (mode == C6SDR_IQ4) lut_build(l.dc_i, l.dc_q, (int32_t)step);
    }
    const bool iq4 = mode == C6SDR_IQ4;
    q.t = (struct c6sdr_tail){0};
    q.h = (struct c6sdr_head){.magic = C6SDR_MAGIC, .version = C6SDR_VERSION, .mode = (uint8_t)mode, .run = esp_random()};
    if (mode != C6SDR_COUNTER) {
        q.h.gain = (uint8_t)gain;
        q.h.flags = iq4 ? 0 : C6SDR_F_MIDRISE;
        q.h.rate_hz = OUT_RATE;
        q.h.freq_khz = freq_mhz * 1000u;
        q.h.dc_i = iq4 ? (int16_t)l.dc_i : 0;
        q.h.dc_q = iq4 ? (int16_t)-l.dc_q : 0;
        q.h.step = (uint16_t)step;
    }
    q.samples_per_word_x4 = mode == C6SDR_COUNTER ? 4 : iq4 ? 16 : 8;
    q.seq = 0;
    q.index = 0;
    q.sent = 0;
    frame_open();
    printf("RUN {\"run\":%" PRIu32 ",\"mode\":%u,\"mhz\":%u,\"gain\":%u,\"dc_i\":%" PRId32 ",\"dc_q\":%" PRId32 ",\"sigma\":%" PRId32 ",\"step\":%u}\n", q.h.run, mode, freq_mhz, gain, l.dc_i, l.dc_q, l.sigma, step);
    fflush(stdout);
    vTaskDelay(pdMS_TO_TICKS(20)); /* let USB empty itself; its interrupt is masked during the run */
    const unsigned irq = portSET_INTERRUPT_MASK_FROM_ISR();
    const int64_t t0 = esp_timer_get_time(), stop_at = seconds ? t0 + (int64_t)seconds * 1000000 : 0;
    const end_t why = mode == C6SDR_COUNTER ? run_counter(stop_at) : run_iq(t0, stop_at, l.gain12);
    const int64_t us = esp_timer_get_time() - t0;
    if (mode != C6SDR_COUNTER) engine_stop();
    portCLEAR_INTERRUPT_MASK_FROM_ISR(irq);
    static const char *const text[] = {"time", "key", "no data"};
    printf("END {\"why\":\"%s\",\"us\":%" PRId64 ",\"frames\":%" PRIu32 ",\"read_by_host\":%" PRIu64 ",\"MB_per_s\":%.3f,\"dropped\":%" PRIu32 ",\"breaks\":%" PRIu32 ",\"gain_bad\":%" PRIu32
           ",\"aborted\":%" PRIu32 ",\"late_max\":%" PRIu32 "}\n",
           text[why], us, q.seq, q.sent, us ? (double)q.sent * C6SDR_FRAME_BYTES / (double)us : 0.0, q.t.dropped, q.t.breaks, q.t.gain_bad, q.t.aborted, q.t.late_max);
}

/* ---- commands ---- */
static void command(char *s) {
    unsigned a;
    char extra;
    if (!strcmp(s, "ID"))
        printf("ID {\"fw\":\"" VERSION "\",\"proto\":%d,\"frame_buffers\":%" PRIu32 ",\"free_heap\":%u,\"mode\":%u,\"mhz\":%u,\"gain\":%u,\"gain_max\":%u,\"scale\":%u,\"sdio_offered\":%" PRIu32 "}\n",
               C6SDR_VERSION, q.n, (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL), mode, freq_mhz, gain, gain_max(), scale, sdio_total);
    else if (!strcmp(s, "TXAUDIT")) {
        wifi_mode_t m = WIFI_MODE_MAX;
        const esp_err_t e = esp_wifi_get_mode(&m);
        printf("TXAUDIT rx_only=%d wifi_mode=%s boot_cal_tones=%" PRIu32 " tones_refused_after_boot=%" PRIu32 "\n", e == ESP_OK && m == WIFI_MODE_NULL && booted,
               m == WIFI_MODE_NULL ? "NULL" : "NOT NULL", tone_boot, tone_refused);
    } else if (!strcmp(s, "MODE COUNTER")) { mode = C6SDR_COUNTER; printf("OK MODE COUNTER\n"); }
    else if (!strcmp(s, "MODE IQ2M") || !strcmp(s, "MODE IQ2M 4")) { mode = C6SDR_IQ4; printf("OK MODE IQ2M 4\n"); }
    else if (!strcmp(s, "MODE IQ2M 8")) { mode = C6SDR_IQ8; printf("OK MODE IQ2M 8\n"); }
    else if (sscanf(s, "FREQ %u %c", &a, &extra) == 1 && a >= 1950 && a <= 2850) { freq_mhz = a; printf("OK FREQ %u\n", a); }
    else if (sscanf(s, "GAIN %u %c", &a, &extra) == 1 && a <= gain_max()) { gain = a; printf("OK GAIN %u\n", a); }
    else if (!strcmp(s, "SCALE AUTO")) { scale = 0; printf("OK SCALE AUTO\n"); }
    else if (sscanf(s, "SCALE %u %c", &a, &extra) == 1 && a >= 16 && a <= 2048) { scale = a; printf("OK SCALE %u\n", a); }
    else if (!strcmp(s, "STOP")) printf("OK STOP\n");
    else if (!strcmp(s, "RUN")) run(0);
    else if (sscanf(s, "RUN %u %c", &a, &extra) == 1) run(a);
    else printf("ERR command\n");
}

void app_main(void) {
    usb_serial_jtag_ll_disable_intr_mask(0xffffffffu); /* the enables survive a reset */
    tables_init();
    owner_idle = REG_READ(R_OWNER);
    radio_init();
    /* Frame buffers last: the Wi-Fi library takes what it needs, all the rest becomes buffer time. */
    while (q.n < MAX_FRAMES && heap_caps_get_free_size(MALLOC_CAP_INTERNAL) > C6SDR_FRAME_BYTES + 10u * 1024u &&
           (q.frame[q.n] = heap_caps_malloc(C6SDR_FRAME_BYTES, MALLOC_CAP_DMA | MALLOC_CAP_INTERNAL)) != NULL)
        q.n++;
    if (q.n < 3) { printf("ERR only %" PRIu32 " frame buffers\n", q.n); return; }
    sdio_init();
    command((char[]){"ID"});
    command((char[]){"TXAUDIT"});
    char line[64];
    unsigned n = 0;
    for (;;) {
        uint8_t c;
        while (key_pressed() && usb_serial_jtag_ll_read_rxfifo(&c, 1) == 1) {
            if (c == '\r' || c == '\n') {
                line[n] = 0;
                if (n) command(line);
                n = 0;
            } else if (n + 1u < sizeof line) line[n++] = (char)c;
        }
        fflush(stdout);
        tx_poll();                 /* the last frames of a run go out here */
        vTaskDelay(1);
    }
}
