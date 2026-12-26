// Structs: values with methods, operators and a destructor.
import common.check;
import std.conv : to;
import std.math : isClose, sqrt;
import std.numeric : gcd;

struct Fraction {
    private long top = 0, bottom = 1;

    this(long top, long bottom = 1) {
        assert(bottom != 0);
        const g = gcd(top < 0 ? -top : top, bottom < 0 ? -bottom : bottom) * (bottom < 0 ? -1 : 1);
        this.top = top / g;
        this.bottom = bottom / g;
    }

    Fraction opBinary(string op)(Fraction o) const if (op == "+" || op == "-") {
        return Fraction(mixin("top * o.bottom " ~ op ~ " o.top * bottom"), bottom * o.bottom);
    }
    Fraction opBinary(string op : "*")(Fraction o) const { return Fraction(top * o.top, bottom * o.bottom); }
    Fraction opUnary(string op : "-")() const { return Fraction(-top, bottom); }
    int opCmp(Fraction o) const {
        const a = top * o.bottom, b = o.top * bottom;
        return (a > b) - (a < b);
    }
    T opCast(T : double)() const { return cast(double) top / bottom; }
    string toString() const { return bottom == 1 ? top.to!string : top.to!string ~ "/" ~ bottom.to!string; }
}

struct Guard {                                         // the destructor runs at the end of the block
    int* closed;
    @disable this(this);                               // there is only ever one
    ~this() { if (closed) ++*closed; }
}

struct Grid {
    int[6] cells;
    ref int opIndex(size_t row, size_t col) return { return cells[row * 3 + col]; }
}

int main() {
    const half = Fraction(1, 2), third = Fraction(1, 3);
    check(half + third == Fraction(5, 6));
    check(half - third == Fraction(1, 6));
    check(half * third == Fraction(2, 12));
    check(-half + half == Fraction(0));
    check(third < half && half >= third);
    check(Fraction(3, -6).toString == "-1/2" && Fraction(8, 4).to!string == "2");
    check(isClose(cast(double) third, 1.0 / 3));

    Fraction[] list = [half, third, Fraction(2)];
    import std.algorithm : maxElement, sort;
    check(list.maxElement == Fraction(2));
    list.sort();
    check(list == [third, half, Fraction(2)]);

    int closed;
    {
        auto guard = Guard(&closed);
        check(closed == 0);
        static assert(!__traits(compiles, { auto copy = guard; }));
    }
    check(closed == 1);

    Grid grid;
    grid[1, 2] = 9;
    check(grid.cells[5] == 9 && grid[1, 2] == 9);
    check(Fraction.init == Fraction(0, 1));
    return done();
}
