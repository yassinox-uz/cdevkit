/* Bit operations on unsigned integers. */
#include "check.h"
#include <limits.h>
#include <stdint.h>

static int count_ones(uint32_t x) {
    int n = 0;
    for (; x; x &= x - 1) n++;            /* each step clears the lowest 1 */
    return n;
}

static uint32_t rotate_left(uint32_t x, unsigned by) {
    by %= 32;
    return by ? (x << by) | (x >> (32 - by)) : x;
}

static uint32_t reverse_bits(uint32_t x) {
    uint32_t y = 0;
    for (int i = 0; i < 32; i++, x >>= 1) y = (y << 1) | (x & 1);
    return y;
}

int main(void) {
    CHECK(count_ones(0) == 0);
    CHECK(count_ones(0xF0F0u) == 8);
    CHECK(count_ones(UINT32_MAX) == 32);
    CHECK(rotate_left(0x80000001u, 1) == 3);
    CHECK(rotate_left(0xABCDu, 0) == 0xABCDu);
    CHECK(rotate_left(0x12345678u, 32) == 0x12345678u);
    CHECK(reverse_bits(1) == 0x80000000u);
    CHECK(reverse_bits(reverse_bits(0xDEADBEEFu)) == 0xDEADBEEFu);

    unsigned flags = 0;
    flags |= 1u << 3;
    CHECK(flags & (1u << 3));
    flags ^= 1u << 3;
    CHECK(flags == 0);
    CHECK(UINT_MAX + 1u == 0);            /* unsigned arithmetic wraps, by definition */
    CHECK((uint8_t)300 == 44);
    return check_done();
}
