// Minimal GD32F470 splash. No interrupts, heap, vendor library or framebuffer.
#include <stdint.h>
#include "pixels.h"

#define REG(address) (*(volatile uint32_t *)(uintptr_t)(address))
#define HALF(address) (*(volatile uint16_t *)(uintptr_t)(address))
#define BIT(n) (1u << (n))
enum {
    C = 0x40020800, D = 0x40020c00, E = 0x40021000,
    CLOCK = 0x40023800, EXMC = 0xa0000000, TIMER2 = 0x40000400
};

void reset(void);
static void fault(void) { for (;;) __asm volatile("wfi"); }
__attribute__((section(".vectors"), used))
const uintptr_t vectors[16] = {
    0x20010000, (uintptr_t)reset, [2 ... 15] = (uintptr_t)fault
};

// Reset clock is IRC16M. Even one cycle per nop gives the minimum delay.
static void wait_ms(unsigned ms) {
    for (unsigned n = ms * 16000u; n; --n) __asm volatile("nop");
}

static void pin(unsigned port, unsigned index, unsigned alternate) {
    unsigned pair = 2 * index;
    unsigned shift = 4 * (index % 8);
    unsigned afr = port + 0x20 + (index / 8) * 4;
    REG(afr) = (REG(afr) & ~(15u << shift)) | (alternate << shift);
    REG(port + 8) |= 3u << pair;
    REG(port) = (REG(port) & ~(3u << pair)) | ((alternate ? 2u : 1u) << pair);
}

static void bus(void) {
    REG(CLOCK + 0x30) |= BIT(2) | BIT(3) | BIT(4);
    REG(CLOCK + 0x38) |= BIT(0);
    REG(CLOCK + 0x40) |= BIT(1);
    __asm volatile("dsb");
    REG(D + 0x18) = BIT(6);
    pin(D, 6, 0);
    // D0..D3, NOE, NWE, NE0, D13..D15 and A16
    const unsigned dpins[] = {14,15,0,1,4,5,7,8,9,10,11};
    for (unsigned i = 0; i < sizeof dpins / sizeof *dpins; ++i)
        pin(D, dpins[i], 12);
    for (unsigned i = 7; i <= 15; ++i) pin(E, i, 12);
    REG(EXMC) = BIT(12) | BIT(4);
    REG(EXMC + 4) = (2u << 16) | (8u << 8) | 3u;
    REG(EXMC) |= BIT(0);
    wait_ms(10);
    REG(D + 0x18) = BIT(22);
    wait_ms(20);
    REG(D + 0x18) = BIT(6);
    wait_ms(150);
}

static void light(void) {
    REG(TIMER2 + 0x28) = 0;
    REG(TIMER2 + 0x2c) = 799;
    REG(TIMER2 + 0x34) = 400;
    REG(TIMER2 + 0x18) = 6u << 4; // PWM, channel 0
    REG(TIMER2 + 0x20) = 1;
    REG(TIMER2 + 0x14) = 1;
    REG(TIMER2) = 1;
    pin(C, 6, 2);
}

static void command(uint16_t value) { HALF(0x60000000) = value; }
static void data(uint16_t value) { HALF(0x60020000) = value; }
static void window(uint16_t axis) {
    command(axis);
    data(0); data(0); data(0); data(239);
}

void reset(void) {
    __asm volatile("cpsid i");
    REG(0xe000ed08) = 0x08000000; // vector table
    bus();
    command(0x11);
    wait_ms(150);
    command(0x21);
    command(0x3a); data(0x55);
    command(0x36); data(0x60);
    window(0x2a);
    window(0x2b);
    command(0x2c);
    for (unsigned i = 0; i < 240 * 240; ++i) data(pixels[i]);
    command(0x29);
    wait_ms(25);
    light();
    for (;;) __asm volatile("wfi");
}
