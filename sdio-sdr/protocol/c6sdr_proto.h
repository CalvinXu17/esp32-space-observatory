/* SPDX-License-Identifier: GPL-2.0-only OR GPL-3.0-only OR MIT */
/* c6sdr_proto.h: the frame format and the SDIO registers. The firmware, the kernel module and the user programs all include this one file.
 * Copyright (C) 2026 Keven Crick
 *
 * A frame is 16,384 bytes, little-endian: head (40) + payload (16,320) + tail (24). It is always sent and read whole.
 * seq rises by one for every frame the chip PRODUCES, sent or not. A frame that was dropped, abandoned or damaged is therefore a hole in seq, never a silent gap.
 * index is the number of the first sample in the frame (counter mode: the first counter value). Two neighbouring frames without a loss satisfy index' = index + samples.
 * crc is the usual CRC-32 (zlib, Ethernet) over all bytes before it. */
#ifndef C6SDR_PROTO_H
#define C6SDR_PROTO_H

#ifdef __KERNEL__
#include <linux/types.h>
typedef __le32 c6sdr_u32;
typedef __le16 c6sdr_u16;
typedef __le16 c6sdr_s16;
typedef __u8 c6sdr_u8;
#else
#include <stdint.h>
typedef uint32_t c6sdr_u32;
typedef uint16_t c6sdr_u16;
typedef int16_t c6sdr_s16;
typedef uint8_t c6sdr_u8;
#endif

#define C6SDR_MAGIC         0x31533643u /* the bytes "C6S1" */
#define C6SDR_VERSION       1
#define C6SDR_FRAME_BYTES   16384
#define C6SDR_HEAD_BYTES    40
#define C6SDR_TAIL_BYTES    24
#define C6SDR_PAYLOAD_BYTES (C6SDR_FRAME_BYTES - C6SDR_HEAD_BYTES - C6SDR_TAIL_BYTES) /* 16,320 */
#define C6SDR_PAYLOAD_WORDS (C6SDR_PAYLOAD_BYTES / 4)                                 /*  4,080 */

/* mode                    payload                                                                                samples per frame */
#define C6SDR_COUNTER 1 /* 32-bit numbers, each one more than the last, over frame borders too                                4,080 */
#define C6SDR_IQ4     2 /* one byte per sample: I in bits 3..0, Q in bits 7..4, both two's complement                        16,320 */
#define C6SDR_IQ8     3 /* four bytes per two samples: I0 I1 Q0 Q1, each int8                                                 8,160 */

/* I and Q in units of 1/32 ADC step:  x = (code + (flags & MIDRISE ? 0.5 : 0)) * step + dc.  The sign of Q is already corrected: a signal above the tuned frequency is a positive frequency. */
#define C6SDR_F_MIDRISE 1u

struct c6sdr_head {
    c6sdr_u32 magic;
    c6sdr_u8 version, mode, gain, flags;
    c6sdr_u32 seq;
    c6sdr_u32 run;                /* random number of this run */
    c6sdr_u32 index_lo, index_hi;
    c6sdr_u32 rate_hz;            /* 0 in counter mode */
    c6sdr_u32 freq_khz;
    c6sdr_s16 dc_i, dc_q;
    c6sdr_u16 step, reserved;
};

struct c6sdr_tail {               /* totals since the start of the run */
    c6sdr_u32 late_max;           /* ring words the CPU was behind at the worst bank change; the limit is 7,168 */
    c6sdr_u32 dropped;            /* frames thrown away because the host did not read in time */
    c6sdr_u32 breaks;             /* ring restarts: samples are missing, seq and index both jump */
    c6sdr_u32 gain_bad;           /* bank units in which the receiver gain changed */
    c6sdr_u32 aborted;            /* frames given up because the host asked for a resync */
    c6sdr_u32 crc;
};

/* ---- SDIO function 1, block size 512. Host addresses; the chip's own names are in its reference manual, SDIO slave chapter. ---- */
#define C6SDR_SDIO_VENDOR   0x0092
#define C6SDR_SDIO_DEVICE   0x6666
#define C6SDR_SDIO_BLOCK    512
#define C6SDR_REG_PKT_LEN   0x060    /* bits 19..0: bytes offered since reset, modulo 2^20 */
#define C6SDR_REG_TOKEN     0x06c    /* host writes any new number: "resync" */
#define C6SDR_REG_ACK       0x070    /* chip answers with the same number once REG_BASE is valid */
#define C6SDR_REG_BASE      0x074    /* value of PKT_LEN at which the next whole frame begins */
#define C6SDR_LEN_MASK      0xfffffu
#define C6SDR_FIFO_END      0x1f800  /* to read n bytes, send CMD53 with incrementing address (OP code 1) at FIFO_END - n */

#endif
