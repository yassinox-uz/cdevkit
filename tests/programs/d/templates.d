// Templates, constraints, static if, and code that runs in the compiler.
import common.check;
import std.traits : isFloatingPoint, isIntegral, isNumeric;

T largest(T)(T first, T[] rest...) {
    foreach (x; rest) if (x > first) first = x;
    return first;
}

struct Stack(T, size_t capacity = 8) if (capacity > 0) {
    private T[capacity] items;
    private size_t used;

    void push(T value) {
        assert(used < capacity, "full");
        items[used++] = value;
    }
    T pop() {
        assert(used > 0, "empty");
        return items[--used];
    }
    @property size_t length() const { return used; }
}

string kind(T)(T) {
    static if (isIntegral!T) return "whole";
    else static if (isFloatingPoint!T) return "real";
    else static if (is(T : const(char)[])) return "text";
    else static if (is(T == U[], U)) return "array of " ~ U.stringof;
    else return "other";
}

auto total(Args...)(Args args) if (Args.length > 0) {
    typeof(args[0] + 0.0) sum = 0;
    foreach (a; args) sum += a;                        // unrolled by the compiler
    return sum;
}

int[] primesBelow(int n) {
    int[] found;
    outer: foreach (k; 2 .. n) {
        foreach (p; found) if (k % p == 0) continue outer;
        found ~= k;
    }
    return found;
}
enum primes = primesBelow(30);                         // computed while compiling
static assert(primes.length == 10);

string accessor(string name) { return "int " ~ name ~ "() const { return values[\"" ~ name ~ "\"]; }"; }

struct Settings {
    int[string] values;
    mixin(accessor("width"));                          // text becomes code
    mixin(accessor("height"));
}

int main() {
    check(largest(3, 9, 4) == 9 && largest("pear", "apple") == "pear");
    Stack!(string, 2) s;
    s.push("a");
    s.push("b");
    checkThrows!Error(s.push("c"));
    check(s.pop == "b" && s.pop == "a" && s.length == 0);
    static assert(!__traits(compiles, Stack!(int, 0)));

    check(kind(1) == "whole" && kind(1.5) == "real" && kind("x") == "text");
    check(kind([1, 2]) == "array of int" && kind('c' == 'c') == "other");
    check(total(1, 2.5, 3L) == 6.5);
    check(primes[$ - 1] == 29);
    check(Settings(["width": 4, "height": 3]).width == 4);

    int calls;
    alias twice = (x) { calls++; return x + x; };
    check(twice(2) == 4 && twice(1.5) == 3.0 && calls == 2);
    static assert(isNumeric!int && !isNumeric!string);
    return done();
}
