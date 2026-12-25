#!/usr/bin/env python3
"""gentab.py: every constant table of the receiver (rx_tab.h). Floating point is used here, on the build computer, and nowhere in the receiver."""
import numpy as np
o = ["/* rx_tab.h: written by gentab.py. Do not edit. */", "#pragma once", "#include <stdint.h>"]
def arr(ty, name, v, dims=""): v = [int(x) for x in np.asarray(v).ravel()]; o.append("RXCONST %s %s%s = {%s};" % (ty, name, dims or "[%d]" % len(v), ",".join(map(str, v))))
pi = np.pi
# e^(+i 2 pi n / 2048), Q14, (cos, sin)
n = np.arange(2048); arr("int16_t", "TW", np.round(16384 * np.stack([np.cos(2 * pi * n / 2048), np.sin(2 * pi * n / 2048)], 1)), "[4096]")
# mixer: (I - jQ) e^(+i 2 pi 9 k / 32), amplitude A, packed (im << 16) + re, one word for I and one for Q
A = 22; W = []
for k in range(32): c, s = int(round(A * np.cos(2 * pi * 9 * k / 32))), int(round(A * np.sin(2 * pi * 9 * k / 32))); W += [((s << 16) + c) & 0xffffffff, ((-c << 16) + s) & 0xffffffff]
arr("uint32_t", "MIXW", W)
def proto(t, fc, half, beta): x = np.clip(1 - (t / half) ** 2, 0, None); return np.where(abs(t) < half, np.sinc(2 * fc * t) * np.i0(beta * np.sqrt(x)) / np.i0(beta), 0)
# 16 -> 7.68 MS/s: 12 phases of 14 taps
H = np.array([proto((n * 25 % 12) / 12 + 6 - np.arange(14), 3.84 / 16, 7.0, 3.6) for n in range(12)]); H *= 88 / H.sum(1, keepdims=True); Hq = np.round(H); assert abs(Hq).sum(1).max() * 8 * A * 2 ** .5 < 32700, abs(Hq).sum(1).max()
arr("int8_t", "FIRW", Hq, "[12][14]")
def resp(fMHz):
    f = np.zeros(len(fMHz), complex)
    for p in range(12): f += np.array([(Hq[p] * np.exp(-2j * pi * x / 16 * ((p * 25 % 12) / 12 + 6 - np.arange(14)))).sum() for x in fMHz])
    return abs(f) / 12 / 88
print("wide filter: gain at 0, 1, 2.25 MHz", resp([0, 1, 2.25]).round(3), " largest above 5.43 MHz %.1f dB" % (20 * np.log10(resp(np.arange(5.43, 8.01, 0.05)).max())))
# 7.68 -> 1.92 MS/s: 20 symmetric taps, Q12, first 10 (half-sample centre is taken care of in the timing)
h = proto(np.arange(20) - 9.5, 0.93 / 7.68, 10.0, 3.0); h *= 4096 / h.sum(); arr("int16_t", "FIRN", np.round(h[:10])); g = lambda f: abs((h * np.exp(-2j * pi * f / 7.68 * np.arange(20))).sum()) / 4096
print("narrow filter: 0.5 MHz %.3f, 1.37 MHz %.1f dB, 1.92 MHz %.1f dB" % (g(.5), 20 * np.log10(g(1.37)), 20 * np.log10(g(1.92))))
# PSS: 62 values per root, Q14; matched filter spectra (2048 bins at 1.92 MS/s, bins -544..544), Q14 at the peak; root 34 is the conjugate of root 29
K = np.r_[-31:0, 1:32]; i = np.arange(62); m = np.where(i < 31, i, i + 1); Z = [np.exp(-1j * pi * u * m * (m + 1) / 63) for u in (25, 29, 34)]
arr("int16_t", "ZC", np.round(16384 * np.stack([[z.real, z.imag] for z in Z]).transpose(0, 2, 1)), "[3][62][2]")
T = []
for z in Z[:2]: s = (z[:, None] * np.exp(2j * pi * K[:, None] * np.arange(128) / 128)).sum(0); S = np.conj(np.fft.fft(s, 2048)); T.append(np.r_[S[-544:], S[:545]])
s34 = np.conj(np.fft.fft((Z[2][:, None] * np.exp(2j * pi * K[:, None] * np.arange(128) / 128)).sum(0), 2048)); s34 = np.r_[s34[-544:], s34[:545]]; T.append(s34)
mx = max(abs(t).max() for t in T); arr("int16_t", "PSSF", np.round(np.stack([[t.real, t.imag] for t in T]).transpose(0, 2, 1) * 16000 / mx), "[3][1089][2]")
# m-sequences of the SSS as signs
def ms(tp):
    x = [0, 0, 0, 0, 1]
    for i in range(26): x.append(sum(x[i + t] for t in tp) & 1)
    return [1 - 2 * v for v in x]
arr("int8_t", "MS", ms((2, 0))); arr("int8_t", "MC", ms((3, 0))); arr("int8_t", "MZ", ms((4, 2, 1, 0)))
# turbo trellis: state = d1 d2 d3, feedback u ^ d2 ^ d3
nx, pa = np.zeros((8, 2), int), np.zeros((8, 2), int)
for s in range(8):
    for u in range(2): d1, d2, d3 = s >> 2 & 1, s >> 1 & 1, s & 1; f = u ^ d2 ^ d3; pa[s][u] = f ^ d1 ^ d3; nx[s][u] = f << 2 | d1 << 1 | d2
G = lambda u, p: "g%d" % (2 * u + p)
fw = ["b%d=MX(a%d+%s,a%d+%s);" % ((q,) + sum(((s, G(u, pa[s][u])) for s in range(8) for u in range(2) if nx[s][u] == q), ())) for q in range(8)]
bw = ["c%d=MX(b%d+%s,b%d+%s);" % (s, nx[s][0], G(0, pa[s][0]), nx[s][1], G(1, pa[s][1])) for s in range(8)]
z = ["z%d=%s;" % (u, "".join("MX(" for _ in range(7)) + "a[0]+b%d+%s" % (nx[0][u], G(u, pa[0][u])) + "".join(",a[%d]+b%d+%s)" % (s, nx[s][u], G(u, pa[s][u])) for s in range(1, 8))) for u in range(2)]
o += ["#define TB_FWD " + "".join(fw), "#define TB_BWD " + "".join(bw), "#define TB_LLR " + "".join(z)]
arr("int8_t", "PMC", [1, 17, 9, 25, 5, 21, 13, 29, 3, 19, 11, 27, 7, 23, 15, 31, 0, 16, 8, 24, 4, 20, 12, 28, 2, 18, 10, 26, 6, 22, 14, 30]); arr("int8_t", "PMT", [int("{:05b}".format(i)[::-1], 2) for i in range(32)])
open("rx_tab.h", "w").write("\n".join(o) + "\n")
