// Numbers: sizes, limits, conversions, checked arithmetic, big integers.
import common.check;
import core.checkedint : adds, muls;
import std.bigint : BigInt;
import std.conv : ConvOverflowException, octal, to;
import std.math : abs, isClose, isInfinity, isNaN, sqrt;

int main() {
    static assert(int.sizeof == 4 && long.sizeof == 8 && char.sizeof == 1);    // on every system
    check(int.max + 1 == int.min);                     // wraps, by definition
    check(7 / 2 == 3 && -7 / 2 == -3 && -7 % 2 == -1);
    check(2 ^^ 10 == 1024 && 2.0 ^^ -1 == 0.5);
    check(1_000_000 * 1_000_000L == 1_000_000_000_000);

    bool overflow;
    check(adds(1, 2, overflow) == 3 && !overflow);
    muls(100_000, 100_000, overflow);
    check(overflow);

    static assert(!__traits(compiles, { int i = 3.5; }));        // nothing is lost silently
    static assert(!__traits(compiles, { long big; int i = big; }));
    check(cast(int) 3.99 == 3 && 3.99.to!int == 3);
    check(200.to!ubyte == 200);
    checkThrows!ConvOverflowException(300.to!ubyte);

    double none;
    check(none.isNaN);                                 // a double starts as "not a number"
    int zero;
    check(zero == 0);
    double tenth = 0.1, fifth = 0.2;
    check(tenth + fifth != 0.3 && isClose(tenth + fifth, 0.3));
    check((double.max * 2).isInfinity && sqrt(-1.0).isNaN);

    BigInt big = BigInt("123456789012345678901234567890");
    check((big * big).to!string == "15241578753238836750495351562536198787501905199875019052100");
    check(big % 97 == BigInt("123456789012345678901234567890") - big / 97 * 97);
    check(0xFF == 255 && 0b101 == 5 && octal!17 == 15);
    check(abs(-5) == 5 && (5 & 3) == 1 && (5 ^ 3) == 6 && (-8 >> 1) == -4 && (-8 >>> 28) == 15);
    return done();
}
