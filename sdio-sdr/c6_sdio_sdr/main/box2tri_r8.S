/* box2tri_r8.S: 8:1 decimating filter for the ESP32-C6 (box(2) * triangle), 7.06 cycles per input sample. Copyright (C) 2026 Keven Crick. SPDX-License-Identifier: GPL-3.0-only */
  .section .iram1.box2tri_r8,"ax",@progbits
  .globl box2tri_r8
  .type box2tri_r8,@function
  .balign 4
box2tri_r8: // (ring, out, nblk, state)
  srli a6, a2, 2
  beqz a6, .L0box2tri_r8
  addi sp, sp, -64
  sw a2, 0(sp)
  sw ra, 4(sp)
  sw s0, 8(sp)
  sw s1, 12(sp)
  sw s10, 16(sp)
  sw s11, 20(sp)
  sw s2, 24(sp)
  sw s3, 28(sp)
  sw s4, 32(sp)
  sw s5, 36(sp)
  sw s6, 40(sp)
  sw s7, 44(sp)
  sw s8, 48(sp)
  sw s9, 52(sp)
  mv a2, a6
  lw t0, 0(a3)
  lw a7, 4(a3)
  slli a7, a7, 16
  add t0, t0, a7
  li a7, 402659328
  add t0, t0, a7
  lw a7, 8(a3)
  slli a7, a7, 20
  li t1, 0x80200
  or a7, a7, t1
  li t1, 0
  li a5, 64512
  li a4, -1073725440
  li a6, 32768
  .balign 4
1:
  lw t2, 0(a0)
  lw t3, 4(a0)
  xor t2, t2, a7
  or t4, t1, t2
  srli t5, t2, 10
  xor t3, t3, a7
  srli t6, t3, 10
  lw s0, 8(a0)
  lw s1, 12(a0)
  xor s0, s0, a7
  srli s2, s0, 10
  xor s1, s1, a7
  srli s3, s1, 10
  lw s4, 16(a0)
  lw s5, 20(a0)
  xor s4, s4, a7
  srli s6, s4, 10
  xor s5, s5, a7
  srli s7, s5, 10
  lw s8, 24(a0)
  lw s9, 28(a0)
  xor s8, s8, a7
  srli s10, s8, 10
  xor s9, s9, a7
  srli s11, s9, 10
  add s9, s9, s8
  add s10, s11, s10
  add s5, s9, s5
  add s7, s10, s7
  add s4, s5, s4
  add s6, s7, s6
  add s1, s4, s1
  add s3, s6, s3
  add s1, s1, s0
  add s2, s3, s2
  add t3, s1, t3
  add t6, s2, t6
  add t3, t3, t2
  add t6, t6, t5
  add s4, s4, s1
  add s6, s6, s2
  add s4, s9, s4
  add s10, s10, s6
  slli t3, t3, 2
  slli t6, t6, 2
  sub t3, t3, s4
  sub t6, t6, s10
  mul t6, t6, a5
  add t3, t6, t3
  mul s10, s10, a5
  add s10, s10, s4
  add t3, t0, t3
  add t3, t3, a4
  xor t3, t3, a6
  sw t3, 0(a1)
  lw t3, 32(a0)
  lw s4, 36(a0)
  xor t3, t3, a7
  or t4, t4, t3
  srli t6, t3, 10
  xor s4, s4, a7
  srli s6, s4, 10
  lw s9, 40(a0)
  lw s2, 44(a0)
  xor s9, s9, a7
  srli s1, s9, 10
  xor s2, s2, a7
  srli t5, s2, 10
  lw t2, 48(a0)
  lw s3, 52(a0)
  xor t2, t2, a7
  srli s0, t2, 10
  xor s3, s3, a7
  srli s7, s3, 10
  lw s5, 56(a0)
  lw s11, 60(a0)
  xor s5, s5, a7
  srli s8, s5, 10
  xor s11, s11, a7
  srli ra, s11, 10
  add s11, s11, s5
  add s8, ra, s8
  add s3, s11, s3
  add s7, s8, s7
  add t2, s3, t2
  add s0, s7, s0
  add s2, t2, s2
  add t5, s0, t5
  add s2, s2, s9
  add s1, t5, s1
  add s4, s2, s4
  add s6, s1, s6
  add s4, s4, t3
  add s6, s6, t6
  add t2, t2, s2
  add s0, s0, s1
  add t2, s11, t2
  add s8, s8, s0
  slli s4, s4, 2
  slli s6, s6, 2
  sub s4, s4, t2
  sub s6, s6, s8
  mul s6, s6, a5
  add s6, s6, s4
  mul s8, s8, a5
  add t2, s8, t2
  add s10, s10, s6
  add s10, s10, a4
  xor s10, s10, a6
  sw s10, 4(a1)
  lw s10, 64(a0)
  lw s6, 68(a0)
  xor s10, s10, a7
  or t4, t4, s10
  srli s8, s10, 10
  xor s6, s6, a7
  srli s4, s6, 10
  lw s0, 72(a0)
  lw s11, 76(a0)
  xor s0, s0, a7
  srli s1, s0, 10
  xor s11, s11, a7
  srli s2, s11, 10
  lw t6, 80(a0)
  lw t3, 84(a0)
  xor t6, t6, a7
  srli t5, t6, 10
  xor t3, t3, a7
  srli s9, t3, 10
  lw s7, 88(a0)
  lw s3, 92(a0)
  xor s7, s7, a7
  srli ra, s7, 10
  xor s3, s3, a7
  srli s5, s3, 10
  add s3, s3, s7
  add s5, s5, ra
  add t3, s3, t3
  add s9, s5, s9
  add t6, t3, t6
  add t5, s9, t5
  add s11, t6, s11
  add s2, t5, s2
  add s0, s11, s0
  add s1, s2, s1
  add s6, s0, s6
  add s4, s1, s4
  add s10, s6, s10
  add s4, s4, s8
  add s0, t6, s0
  add s1, t5, s1
  add s3, s3, s0
  add s5, s5, s1
  slli s10, s10, 2
  slli s4, s4, 2
  sub s10, s10, s3
  sub s4, s4, s5
  mul s4, s4, a5
  add s4, s4, s10
  mul s5, s5, a5
  add s5, s5, s3
  add s4, t2, s4
  add s4, s4, a4
  xor s4, s4, a6
  sw s4, 8(a1)
  lw s4, 96(a0)
  lw t2, 100(a0)
  xor s4, s4, a7
  or t1, t4, s4
  srli t4, s4, 10
  xor t2, t2, a7
  srli s3, t2, 10
  lw s10, 104(a0)
  lw s1, 108(a0)
  xor s10, s10, a7
  srli s0, s10, 10
  xor s1, s1, a7
  srli t5, s1, 10
  lw t6, 112(a0)
  lw s8, 116(a0)
  xor t6, t6, a7
  srli s6, t6, 10
  xor s8, s8, a7
  srli s2, s8, 10
  lw s11, 120(a0)
  lw s9, 124(a0)
  xor s11, s11, a7
  srli t3, s11, 10
  xor s9, s9, a7
  srli ra, s9, 10
  add s11, s9, s11
  add t3, ra, t3
  add s8, s11, s8
  add s2, t3, s2
  add s8, s8, t6
  add s2, s2, s6
  add s1, s8, s1
  add t5, s2, t5
  add s10, s1, s10
  add s0, t5, s0
  add t2, s10, t2
  add s3, s0, s3
  add t2, t2, s4
  add s3, s3, t4
  add s8, s8, s10
  add s0, s2, s0
  add s11, s11, s8
  add t3, t3, s0
  slli t2, t2, 2
  slli s3, s3, 2
  sub t2, t2, s11
  sub s3, s3, t3
  mul s3, s3, a5
  add t2, s3, t2
  mul t3, t3, a5
  add t0, t3, s11
  add s5, s5, t2
  add s5, s5, a4
  xor s5, s5, a6
  sw s5, 12(a1)
  addi a0, a0, 128
  addi a1, a1, 16
  addi a2, a2, -1
  bnez a2, 1b
  li a2, 402659328
  sub t0, t0, a2
  slli a2, t0, 16
  srai a2, a2, 16
  sub t0, t0, a2
  srai t0, t0, 16
  sw a2, 0(a3)
  sw t0, 4(a3)
  srli t1, t1, 20
  lw a2, 12(a3)
  or a2, a2, t1
  sw a2, 12(a3)
  lw a2, 0(sp)
  lw ra, 4(sp)
  lw s0, 8(sp)
  lw s1, 12(sp)
  lw s10, 16(sp)
  lw s11, 20(sp)
  lw s2, 24(sp)
  lw s3, 28(sp)
  lw s4, 32(sp)
  lw s5, 36(sp)
  lw s6, 40(sp)
  lw s7, 44(sp)
  lw s8, 48(sp)
  lw s9, 52(sp)
  addi sp, sp, 64
.L0box2tri_r8:
  andi a2, a2, 3
  mv a6, a2
  beqz a6, .L1box2tri_r8
  addi sp, sp, -64
  sw a2, 0(sp)
  sw s0, 4(sp)
  sw s1, 8(sp)
  sw s10, 12(sp)
  sw s2, 16(sp)
  sw s3, 20(sp)
  sw s4, 24(sp)
  sw s5, 28(sp)
  sw s6, 32(sp)
  sw s7, 36(sp)
  sw s8, 40(sp)
  sw s9, 44(sp)
  mv a2, a6
  lw t0, 0(a3)
  lw a7, 4(a3)
  slli a7, a7, 16
  add t0, t0, a7
  li a7, 402659328
  add t0, t0, a7
  lw a7, 8(a3)
  slli a7, a7, 20
  li t1, 0x80200
  or a7, a7, t1
  li t1, 0
  li a5, 64512
  li a4, -1073725440
  li a6, 32768
  .balign 4
1:
  lw t2, 0(a0)
  lw t3, 4(a0)
  xor t2, t2, a7
  or t1, t1, t2
  srli t4, t2, 10
  xor t3, t3, a7
  srli t5, t3, 10
  lw t6, 8(a0)
  lw s0, 12(a0)
  xor t6, t6, a7
  srli s1, t6, 10
  xor s0, s0, a7
  srli s2, s0, 10
  lw s3, 16(a0)
  lw s4, 20(a0)
  xor s3, s3, a7
  srli s5, s3, 10
  xor s4, s4, a7
  srli s6, s4, 10
  lw s7, 24(a0)
  lw s8, 28(a0)
  xor s7, s7, a7
  srli s9, s7, 10
  xor s8, s8, a7
  srli s10, s8, 10
  add s8, s8, s7
  add s9, s10, s9
  add s4, s8, s4
  add s6, s9, s6
  add s3, s4, s3
  add s5, s6, s5
  add s0, s3, s0
  add s2, s5, s2
  add s0, s0, t6
  add s1, s2, s1
  add t3, s0, t3
  add t5, s1, t5
  add t3, t3, t2
  add t5, t5, t4
  add s3, s3, s0
  add s5, s5, s1
  add s3, s8, s3
  add s9, s9, s5
  slli t3, t3, 2
  slli t5, t5, 2
  sub t3, t3, s3
  sub t5, t5, s9
  mul t5, t5, a5
  add t3, t5, t3
  add t3, t0, t3
  add t3, t3, a4
  xor t3, t3, a6
  sw t3, 0(a1)
  mul s9, s9, a5
  add t0, s9, s3
  addi a0, a0, 32
  addi a1, a1, 4
  addi a2, a2, -1
  bnez a2, 1b
  li a2, 402659328
  sub t0, t0, a2
  slli a2, t0, 16
  srai a2, a2, 16
  sub t0, t0, a2
  srai t0, t0, 16
  sw a2, 0(a3)
  sw t0, 4(a3)
  srli t1, t1, 20
  lw a2, 12(a3)
  or a2, a2, t1
  sw a2, 12(a3)
  lw a2, 0(sp)
  lw s0, 4(sp)
  lw s1, 8(sp)
  lw s10, 12(sp)
  lw s2, 16(sp)
  lw s3, 20(sp)
  lw s4, 24(sp)
  lw s5, 28(sp)
  lw s6, 32(sp)
  lw s7, 36(sp)
  lw s8, 40(sp)
  lw s9, 44(sp)
  addi sp, sp, 64
.L1box2tri_r8:
  ret
  .size box2tri_r8, .-box2tri_r8
