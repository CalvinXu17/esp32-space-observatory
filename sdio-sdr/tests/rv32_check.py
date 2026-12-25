#!/usr/bin/env python3
"""rv32_check.py ELF: runs the hot functions out of the BUILT firmware image in a small RV32IMC interpreter.
1. Bit-exact: filter, 4-bit packing, 8-bit packing, counter and CRC against independent numpy/zlib references.
2. Cycle model: one instruction per cycle, a loaded value usable 2 cycles after the load. The model is checked against the one number measured on this chip, 7.061 cycles
   per sample for the filter. A peripheral read is assumed to take 12 cycles. It knows nothing of SRAM contention or cache misses:
   the margin it prints is a model, not a measurement.
Copyright (C) 2026 Keven Crick. SPDX-License-Identifier: GPL-3.0-only"""
import struct, sys, zlib
import numpy as np

M = 0xffffffff
sx = lambda v, b: (v & (1 << b) - 1) - ((v >> b - 1 & 1) << b)

class Elf:
    def __init__(s, path):
        d = open(path, 'rb').read()
        assert d[:4] == b'\x7fELF' and d[4] == 1 and struct.unpack_from('<H', d, 18)[0] == 243
        phoff, shoff = struct.unpack_from('<II', d, 28); phn = struct.unpack_from('<H', d, 44)[0]; shn = struct.unpack_from('<H', d, 48)[0]
        s.seg = [(v, d[o:o + f]) for t, o, v, _, f, _, _, _ in (struct.unpack_from('<8I', d, phoff + 32 * i) for i in range(phn)) if t == 1 and f]
        sh = [struct.unpack_from('<10I', d, shoff + 40 * i) for i in range(shn)]
        s.sym = {}
        for h in sh:
            if h[1] == 2:
                st = sh[h[6]][4]
                for o in range(h[4], h[4] + h[5], 16):
                    n, v = struct.unpack_from('<II', d, o); s.sym[d[st + n:d.index(b'\0', st + n)].decode()] = v

class Cpu:
    BASE, SIZE = 0x40800000, 0x80000
    def __init__(s, elf):
        s.m = bytearray(s.SIZE); s.x = [0] * 32; s.cache = {}; s.io = None; s.t = 0
        for v, b in elf.seg:
            if s.BASE <= v < s.BASE + s.SIZE: s.m[v - s.BASE:v - s.BASE + len(b)] = b
    def poke(s, a, b): s.m[a - s.BASE:a - s.BASE + len(b)] = bytes(b)
    def peek(s, a, n): return bytes(s.m[a - s.BASE:a - s.BASE + n])
    def decode(s, pc):
        w = int.from_bytes(s.peek(pc, 4), 'little')
        if w & 3 == 3:
            op, rd, f3, r1, r2, f7 = w & 127, w >> 7 & 31, w >> 12 & 7, w >> 15 & 31, w >> 20 & 31, w >> 25
            I = sx(w >> 20, 12)
            if op == 0x37: return 'li', rd, 0, 0, w & 0xfffff000, 4
            if op == 0x17: return 'li', rd, 0, 0, pc + (w & 0xfffff000) & M, 4
            if op == 0x6f: return 'jal', rd, 0, 0, pc + sx((w >> 31) << 20 | (w >> 12 & 255) << 12 | (w >> 20 & 1) << 11 | (w >> 21 & 1023) << 1, 21), 4
            if op == 0x67: return 'jalr', rd, r1, 0, I, 4
            if op == 0x63: return ('beq', 'bne', 0, 0, 'blt', 'bge', 'bltu', 'bgeu')[f3], 0, r1, r2, pc + sx((w >> 31) << 12 | (w >> 7 & 1) << 11 | (w >> 25 & 63) << 5 | (w >> 8 & 15) << 1, 13), 4
            if op == 0x03: return ('lb', 'lh', 'lw', 0, 'lbu', 'lhu')[f3], rd, r1, 0, I, 4
            if op == 0x23: return ('sb', 'sh', 'sw')[f3], 0, r1, r2, sx(f7 << 5 | rd, 12), 4
            if op == 0x13:
                if f3 == 1: return 'slli', rd, r1, 0, r2, 4
                if f3 == 5: return 'srai' if f7 else 'srli', rd, r1, 0, r2, 4
                return ('addi', 0, 'slti', 'sltiu', 'xori', 0, 'ori', 'andi')[f3], rd, r1, 0, I, 4
            if op == 0x33:
                if f7 == 1: return ('mul', 'mulh', 'mulhsu', 'mulhu', 'div', 'divu', 'rem', 'remu')[f3], rd, r1, r2, 0, 4
                return ('sub' if f7 else 'add', 'sll', 'slt', 'sltu', 'xor', 'sra' if f7 else 'srl', 'or', 'and')[f3], rd, r1, r2, 0, 4
            if op == 0x0f: return 'fence', 0, 0, 0, 0, 4
            if op == 0x73 and f3 == 2 and w >> 20 == 0x7e2: return 'cycle', rd, 0, 0, 0, 4
            raise SystemExit(f'opcode {w:08x} at {pc:08x}')
        w &= 0xffff; q, f = w & 3, w >> 13; rd = w >> 7 & 31; rs2 = w >> 2 & 31; a, b = 8 + (w >> 7 & 7), 8 + (w >> 2 & 7)
        i6 = sx((w >> 12 & 1) << 5 | w >> 2 & 31, 6)
        if q == 0:
            if f == 0: return 'addi', b, 2, 0, (w >> 7 & 15) << 6 | (w >> 11 & 3) << 4 | (w >> 5 & 1) << 3 | (w >> 6 & 1) << 2, 2
            o = (w >> 10 & 7) << 3 | (w >> 6 & 1) << 2 | (w >> 5 & 1) << 6
            if f == 2: return 'lw', b, a, 0, o, 2
            if f == 6: return 'sw', 0, a, b, o, 2
            if f == 4:   # Zcb byte and half-word access, if the compiler uses it
                k = w >> 10 & 7; ob = (w >> 5 & 1) << 1 | w >> 6 & 1
                if k == 0: return 'lbu', b, a, 0, ob, 2
                if k == 1: return 'lh' if w >> 6 & 1 else 'lhu', b, a, 0, (w >> 5 & 1) << 1, 2
                if k == 2: return 'sb', 0, a, b, ob, 2
                if k == 3: return 'sh', 0, a, b, (w >> 5 & 1) << 1, 2
        if q == 1:
            j = pc + sx((w >> 12 & 1) << 11 | (w >> 8 & 1) << 10 | (w >> 9 & 3) << 8 | (w >> 6 & 1) << 7 | (w >> 7 & 1) << 6 | (w >> 2 & 1) << 5 | (w >> 11 & 1) << 4 | (w >> 3 & 7) << 1, 12)
            br = pc + sx((w >> 12 & 1) << 8 | (w >> 5 & 3) << 6 | (w >> 2 & 1) << 5 | (w >> 10 & 3) << 3 | (w >> 3 & 3) << 1, 9)
            if f == 0: return 'addi', rd, rd, 0, i6, 2
            if f == 1: return 'jal', 1, 0, 0, j, 2
            if f == 2: return 'li', rd, 0, 0, i6 & M, 2
            if f == 3:
                if rd == 2: return 'addi', 2, 2, 0, sx((w >> 12 & 1) << 9 | (w >> 3 & 3) << 7 | (w >> 5 & 1) << 6 | (w >> 2 & 1) << 5 | (w >> 6 & 1) << 4, 10), 2
                return 'li', rd, 0, 0, i6 << 12 & M, 2
            if f == 4:
                k = w >> 10 & 3
                if k < 3: return ('srli', 'srai', 'andi')[k], a, a, 0, i6 if k == 2 else i6 & 63, 2
                if not w >> 12 & 1: return ('sub', 'xor', 'or', 'and')[w >> 5 & 3], a, a, b, 0, 2
            if f == 5: return 'jal', 0, 0, 0, j, 2
            if f >= 6: return ('beq', 'bne')[f - 6], 0, a, 0, br, 2
        if q == 2:
            if f == 0: return 'slli', rd, rd, 0, i6 & 63, 2
            if f == 2: return 'lw', rd, 2, 0, (w >> 2 & 3) << 6 | (w >> 12 & 1) << 5 | (w >> 4 & 7) << 2, 2
            if f == 6: return 'sw', 0, 2, rs2, (w >> 7 & 3) << 6 | (w >> 9 & 15) << 2, 2
            if f == 4:
                if rs2: return 'add', rd, rd if w >> 12 & 1 else 0, rs2, 0, 2
                return 'jalr', w >> 12 & 1, rd, 0, 0, 2
        raise SystemExit(f'opcode {w:04x} at {pc:08x}')
    def call(s, addr, *args, load=2):
        x = s.x; x[1] = 0xdead0000; x[2] = s.BASE + 0x1f000
        for i, a in enumerate(args): x[10 + i] = a & M
        pc, t, ready = addr, s.t, [0] * 32; t0 = t; io = s.io
        while pc != 0xdead0000:
            if io and pc in io.rom:             # library calls that need no model: result, then return
                t = io.rom[pc](s, t); pc = x[1]; continue
            d = s.cache.get(pc)
            if d is None: d = s.cache[pc] = s.decode(pc)
            op, rd, r1, r2, im, n = d
            t = max(t, ready[r1], ready[r2]); a, b = x[r1], x[r2]; nx = pc + n; r = None; lat = 1
            if op == 'add': r = a + b
            elif op == 'lw':
                ad = a + im & M
                if ad >= 0x60000000: r = io.read(ad, t); lat = io.READ
                else:
                    r = int.from_bytes(s.peek(ad, 4), 'little'); lat = load
                    if io: io.touch(ad)
            elif op == 'xor': r = a ^ b
            elif op == 'srli': r = a >> im
            elif op == 'slli': r = a << im
            elif op == 'addi': r = a + im
            elif op == 'andi': r = a & im
            elif op == 'and': r = a & b
            elif op == 'or': r = a | b
            elif op == 'sub': r = a - b
            elif op == 'lbu': r = s.m[(a + im & M) - s.BASE]; lat = load
            elif op == 'sw':
                ad = a + im & M
                if ad >= 0x60000000: io.write(ad, b, t)
                else:
                    s.poke(ad, b.to_bytes(4, 'little'))
                    if io: io.touch(ad)
            elif op == 'mul': r = a * b
            elif op == 'li': r = im
            elif op == 'srai': r = sx(a, 32) >> im
            elif op in ('bne', 'beq', 'bltu', 'bgeu'):
                if {'bne': a != b, 'beq': a == b, 'bltu': a < b, 'bgeu': a >= b}[op]: nx = im
            elif op == 'jalr': r = nx; nx = a + im & M & ~1
            elif op == 'jal': r = nx; nx = im
            elif op == 'fence': pass
            elif op == 'remu': r = a % b if b else a; t += 34
            elif op == 'divu': r = a // b if b else M; t += 34
            elif op == 'cycle': r = t
            elif op in ('sll', 'srl'): r = a << (b & 31) if op == 'sll' else a >> (b & 31)
            elif op == 'mulhu': r = a * b >> 32
            elif op in ('slt', 'sltu', 'sltiu'): r = int(a < (b if op == 'sltu' else im & M)) if op != 'slt' else int(sx(a, 32) < sx(b, 32))
            elif op == 'sb': s.m[(a + im & M) - s.BASE] = b & 255
            elif op == 'sh': s.poke(a + im & M, (b & 0xffff).to_bytes(2, 'little'))
            elif op == 'lhu': r = int.from_bytes(s.peek(a + im & M, 2), 'little'); lat = load
            elif op in ('blt', 'bge'):
                if (sx(a, 32) < sx(b, 32)) == (op == 'blt'): nx = im
            elif op in ('xori', 'ori'): r = a ^ im & M if op == 'xori' else a | im & M
            else: raise SystemExit(f'{op} at {pc:08x} not needed until now')
            if rd: x[rd] = r & M; ready[rd] = t + lat
            t += 1; pc = nx
        s.t = t if io else 0
        return x[10], t - t0

class Board:
    """The registers run_iq() uses: dump engine (one word per `per` tenths of a cycle, 100 on the chip, into the bank the owner register names), SDIO transmit side with a host that reads 15 MB/s, USB status."""
    READ = 12                                   # cycles until a peripheral register read returns: assumption
    def __init__(s, cpu, stop, rng, per):
        s.per = per; s.c, s.stop, s.reg, s.on, s.n, s.src = cpu, stop, {}, False, 0, (rng.integers(-300, 300, 1 << 18) & 1023) | (rng.integers(-300, 300, 1 << 18) & 1023) << 10 | 6 << 20
        s.src = s.src.astype('<u4'); s.frames, s.done, s.total, s.rom, s.seam, s.first = [], None, 0, {}, [], None
    def run_to(s, t):                           # let the engine write everything due by cycle t
        while s.on and s.n * s.per <= 10 * (t - s.t0):
            k = min(10 * (t - s.t0) // s.per + 1 - s.n, 16384 - (s.n + s.idx & 16383), len(s.src) - s.n % len(s.src))
            s.c.poke(0x40820000 + s.bank * 0x20000 + 4 * (s.n + s.idx & 16383), s.src[s.n % len(s.src):][:k].tobytes()); s.n += k
    def touch(s, a):
        if 0x40820000 <= a < 0x40860000 and s.on and (a - 0x40820000) // 0x20000 == s.bank: raise SystemExit(f'CPU used the bank the engine owns, {a:08x}')
    def read(s, a, t):
        if t > 2 * s.stop + 3200000: raise SystemExit('the loop does not end')
        if a == 0x600a9008:
            s.run_to(t); s.last = s.n
            if s.on and s.first is None: s.first = s.n
            return (s.n + s.idx & 16383) if s.on else 15 << 15
        if a == 0x60017004: return (1 << 17) if s.done is not None and t >= s.done else 0
        if a == 0x6000f004: return 4 if t > s.stop else 0
        return s.reg.get(a, 0)
    def write(s, a, v, t):
        s.run_to(t)
        if a == 0x60095004:
            own = v >> 9 & 3
            if own and s.on: s.seam.append(s.n - s.last)
            if own: s.bank = own - 1
        if a == 0x600a9004:
            run = v >> 31
            if run and not s.on: s.t0, s.n, s.idx = t, 0, 1234
            s.on = bool(run)
        if a == 0x60017040: s.desc = v
        if a == 0x600170f4:
            d = struct.unpack('<3I', s.c.peek(s.desc, 12)); e = struct.unpack('<3I', s.c.peek(d[2], 12))
            assert d[0] == 8192 | 8192 << 14 | 1 << 31 and e[0] == d[0] | 1 << 30 and e[1] == d[1] + 8192 and e[2] == 0
            s.total = s.total + 16384 & 0xfffff; assert v & 0xfffff == s.total
            s.frames.append(d[1]); s.kept.append(None); s.done = t + int(16384 / 15e6 * 160e6)
        if a == 0x60017010 and v >> 17 & 1 and s.done is not None:
            if s.frames: s.kept[-1] = s.c.peek(s.frames[-1], 16384)
            s.done = None
        s.reg[a] = v

def full_run(e, mode, ms, rng, per=100):
    """run_iq() as built, from engine start to the last frame, with every instruction interpreted. """
    S = e.sym; c = Cpu(e); b = c.io = Board(c, ms * 160000, rng, per); b.kept = []; Q = S['q']; words = lambda *a: struct.pack('<%dI' % len(a), *a)
    def clock(cpu, t): v = t // 160; cpu.x[10], cpu.x[11] = v & M, v >> 32; return t + 60
    def fill(cpu, t): cpu.poke(cpu.x[10], bytes([cpu.x[11] & 255]) * cpu.x[12]); return t + cpu.x[12] // 2 + 20
    b.rom = {S['esp_timer_get_time']: clock, S['memset']: fill}
    t0 = [0] * 256
    for i in range(256):
        v = i
        for _ in range(8): v = v >> 1 ^ (0xEDB88320 if v & 1 else 0)
        t0[i] = v
    tab = [t0]
    for k in range(3): tab.append([p >> 8 ^ t0[p & 255] for p in tab[-1]])
    c.poke(S['crct'], b''.join(words(*t) for t in tab)); c.poke(S['lut_i'], bytes(k >> 5 & 15 for k in range(4096))); c.poke(S['lut_q'], bytes((k >> 5 & 15) << 4 for k in range(4096)))
    c.poke(Q, words(*(0x40860000 + 0x4000 * i for i in range(4)), 0, 0, 0, 0, 0, 4, 0, 0, 0, 0, 0, 0, 16 if mode == 2 else 8, 0, 0))
    c.poke(Q + 80, struct.pack('<I4B4I2I2h2H', 0x31533643, 1, mode, 70, 0, 0, 7, 0, 0, 2000000, 2437000, 0, 0, 128, 0) + bytes(24))
    c.call(S['frame_open']); c.t = 0; c.call(S['run_iq'], 0, 0, 0, 0, 6)
    tail = struct.unpack('<6I', c.peek(Q + 120, 24)); return [f for f in b.kept if f], b, tail

def fir_ref(iq, hist):
    """8:1 decimation, h = box(2) * triangle over 4 groups, written straight from the definition. hist = 8 samples before iq."""
    h = np.convolve(np.ones(2, int), np.kron(np.convolve(np.ones(4, int), np.ones(4, int)), [1, 0])[:13])
    x = np.concatenate([hist, iq]); n = len(iq) // 8
    return np.array([np.dot(x[8 * k + 16 - len(h):8 * k + 16], h[::-1]) for k in range(n)]), h

def b_first(b): return b.first

def main():
    e = Elf(sys.argv[1]); c = Cpu(e); S = e.sym; ok = True; rng = np.random.default_rng(1)
    def check(name, good):
        nonlocal ok; ok &= bool(good); print(('PASS ' if good else 'FAIL ') + name)
    RING_W, OUT, ST, PAY = 0x40820000, 0x40840000, 0x4081f800, 0x40850000
    words = lambda a: np.asarray(a, np.uint32).astype('<u4').tobytes()
    # tables, as tables_init() and lut_build() make them; those two run only once and are compiled for flash
    T = np.zeros((4, 256), np.uint64)
    for i in range(256): T[0, i] = zlib.crc32(bytes([i])) ^ zlib.crc32(b'\0')
    t0 = [0] * 256
    for i in range(256):
        v = i
        for _ in range(8): v = v >> 1 ^ (0xEDB88320 if v & 1 else 0)
        t0[i] = v
    tab = [t0]
    for k in range(3): tab.append([p >> 8 ^ t0[p & 255] for p in tab[-1]])
    c.poke(S['crct'], b''.join(words(t) for t in tab))
    dci, dcq, step = 3776, -1280, 100
    v = (np.arange(4096) << 4).astype(np.uint16).astype(np.int16).astype(int) + 8
    code = lambda u: np.clip(np.floor((2 * u + step) / (2 * step)).astype(int), -8, 7) & 15
    li, lq = code(v - dci), code(dcq - v) << 4
    c.poke(S['lut_i'], li.astype(np.uint8).tobytes()); c.poke(S['lut_q'], lq.astype(np.uint8).tobytes())
    ref = lambda b: zlib.crc32(b) ^ M      # the firmware keeps the register before the final inversion

    # 1. filter
    res = {}
    for name, (i, q) in {'random': (rng.integers(-512, 512, 5120), rng.integers(-512, 512, 5120)), 'all +511': (np.full(5120, 511),) * 2, 'all -512': (np.full(5120, -512),) * 2,
                         'full-scale square': (np.where(rng.integers(0, 2, 5120), 511, -512), np.where(rng.integers(0, 2, 5120), 511, -512))}.items():
        g = 6
        c.poke(RING_W, words((i & 1023) | (q & 1023) << 10 | g << 20)); c.poke(ST, words([0, 0, g, 0])); got = []; at = 0
        for n in (512, 32, 2560, 512, 1504):                 # split calls carry the state over
            c.call(S['box2tri_r8'], RING_W + 4 * at, OUT, n // 8, ST); got.append(np.frombuffer(c.peek(OUT, n // 2), '<i2').reshape(-1, 2)); at += n
        got = np.concatenate(got).astype(int); z = np.zeros(8, int); ri, h = fir_ref(i, z); rq, _ = fir_ref(q, z)
        check(f'filter, {name}: {len(got)} outputs exact, range {got.min()}..{got.max()}', (got[:, 0] == ri).all() and (got[:, 1] == rq).all() and struct.unpack('<I', c.peek(ST + 12, 4))[0] == 0)
        res[name] = got
    print(f'     impulse response {h.tolist()}, sum {h.sum()}')
    c.poke(ST, words([0, 0, 6, 0])); w = np.full(512, 6 << 20, np.uint32); w[256] = 7 << 20; c.poke(RING_W, words(w)); c.call(S['box2tri_r8'], RING_W, OUT, 64, ST)
    check('filter reports a changed gain', struct.unpack('<I', c.peek(ST + 12, 4))[0] != 0)

    # 2. packing and CRC
    x = np.concatenate(list(res.values()))[:2560]; xi, xq = x[:, 0], x[:, 1]; raw = words((xi & 0xffff) | (xq & 0xffff) << 16); c.poke(OUT, raw)
    crc, _ = c.call(S['c6sdr_pack4'], OUT, PAY, 2560, M); b = c.peek(PAY, 2560)
    want = (code(((xi >> 4) << 4) + 8 - dci) | code(dcq - (((xq >> 4) << 4) + 8)) << 4).astype(np.uint8).tobytes()
    check('4-bit packing: 2560 samples exact, CRC equals zlib', b == want and crc == ref(b))
    crc, _ = c.call(S['c6sdr_pack8'], OUT, PAY, 2560, M); b = c.peek(PAY, 5120); a = np.frombuffer(b, np.int8).reshape(-1, 4).astype(int)
    di, dq = (a[:, [0, 1]].reshape(-1) + .5) * 128, (a[:, [2, 3]].reshape(-1) + .5) * 128
    check('8-bit packing: 2560 samples within half a step, Q negated, never clipped, CRC equals zlib', np.abs(di - xi).max() <= 64 and np.abs(dq + xq).max() <= 64 and crc == ref(b))
    crc, _ = c.call(S['c6sdr_count'], PAY, 60, 0xfffffff0, M); b = c.peek(PAY, 240)
    check('counter: 60 words across the 32-bit wrap, CRC equals zlib', b == words((np.arange(60, dtype=np.uint64) + 0xfffffff0) & M) and crc == ref(b))

    # 3. cycle model
    _, t = c.call(S['box2tri_r8'], RING_W, OUT, 320, ST); print(f'model filter, 2560 samples: {t / 2560:.3f} cycles per sample (measured on this chip: 7.061)')
    check('cycle model within 2 % of the measured filter', abs(t / 2560 / 7.061 - 1) < .02)
    # 4. the whole stream loop, as built, against modelled registers
    for name, mode, ms in (('IQ2M 4', 2, 45), ('IQ2M 8', 3, 45)):
        fr, b, tail = full_run(e, mode, ms, rng); n = 16320 if mode == 2 else 8160
        hd = [struct.unpack('<I4BIIII', f[:24]) for f in fr]
        good = all(zlib.crc32(f[:-4]) == struct.unpack('<I', f[-4:])[0] for f in fr) and all(h[5] == k and h[7] == k * n for k, h in enumerate(hd))
        x = b.src; start = ((1234 + b_first(b) + 64) & ~31) - 1234
        i, q = (x & 1023).astype(int), (x >> 10 & 1023).astype(int); i -= (i > 511) * 1024; q -= (q > 511) * 1024
        m = len(fr) * n; pos = (np.arange(start, start + 8 * m)) % len(x); ri, _ = fir_ref(i[pos], np.zeros(8, int)); rq, _ = fir_ref(q[pos], np.zeros(8, int))
        pay = np.frombuffer(b''.join(f[40:-24] for f in fr), np.uint8)
        if mode == 2: want = ((ri & 0xffff) >> 9 & 15) | ((rq & 0xffff) >> 9 & 15) << 4
        else: want = np.stack([(ri >> 7).reshape(-1, 2)[:, 0], (ri >> 7).reshape(-1, 2)[:, 1], (~(rq >> 7)).reshape(-1, 2)[:, 0], (~(rq >> 7)).reshape(-1, 2)[:, 1]], 1).reshape(-1) & 255
        check(f'{name}, {ms} ms, every instruction interpreted: {len(fr)} frames, {len(b.seam)} bank changes, all samples exact, no break', good and len(fr) >= 4 and (pay == want).all() and tail[1:4] == (0, 0, 0))
        print(f'     bank change {min(b.seam)}..{max(b.seam)} words after the first marker index (window 88), worst lateness {tail[0]} words')
        check(f'{name}: seam markers hit with room to spare', min(b.seam) > 0 and max(b.seam) < 60)
        lo, hi = 90, 100                   # tenths of a cycle: too fast, slow enough
        while hi - lo > 1:
            p = (lo + hi) // 2; bad = full_run(e, mode, 12, rng, p)[2][2]; lo, hi = (p, hi) if bad else (lo, p)
        need = hi / 10
        print(f'model {name}: the loop still keeps up with a sample every {need} cycles; the chip delivers one every 10')
        check(f'{name}: at least 2 % of the CPU to spare in the model', need <= 9.8)
    print('RESULT', 'PASS' if ok else 'FAIL'); sys.exit(not ok)
main()
