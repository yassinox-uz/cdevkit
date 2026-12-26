// Delegates, closures, default and named behaviour of parameters, pure functions, UFCS.
import common.check;
import std.functional : compose, partial, pipe, toDelegate;

int delegate() counter(int start) {
    return () => start++;                              // start lives as long as the delegate
}

int apply(int function(int) f, int x) { return f(x); }

void swapThem(ref int a, ref int b) {
    const t = a;
    a = b;
    b = t;
}

void split(int value, out int tens, out int units) {
    tens = value / 10;
    units = value % 10;
}

int calls;
bool costly() {
    calls++;
    return true;
}
bool either(bool first, lazy bool second) { return first || second; }

pure nothrow @safe @nogc int squared(int x) { return x * x; }

long power(long base, uint exponent = 2) {
    long result = 1;
    foreach (_; 0 .. exponent) result *= base;
    return result;
}

int main() {
    auto a = counter(5), b = counter(100);
    a();
    a();
    check(a() == 7 && b() == 100);

    check(apply(&squared, 6) == 36);
    check(apply(x => x - 1, 6) == 5);
    check(6.squared == 36 && 2.power(10) == 1024);     // f(x) and x.f() are the same call
    check(power(7) == 49);

    int x = 1, y = 2;
    swapThem(x, y);
    check(x == 2 && y == 1);
    int tens, units;
    split(47, tens, units);
    check(tens == 4 && units == 7);

    check(either(true, costly()) && calls == 0);       // lazy: never evaluated
    check(either(false, costly()) && calls == 1);

    alias twicePlusOne = pipe!(v => v * 2, v => v + 1);
    alias plusOneTwice = compose!(v => v * 2, v => v + 1);
    check(twicePlusOne(5) == 11 && plusOneTwice(5) == 12);
    alias cube = partial!((uint n, long v) => power(v, n), 3);
    check(cube(4) == 64);
    enum atCompileTime = squared(12);
    static assert(atCompileTime == 144);

    int delegate(int) keep = toDelegate(&squared);
    check(keep(3) == 9);
    return done();
}
