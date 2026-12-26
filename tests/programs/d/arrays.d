// Dynamic arrays, slices and whole-array operations.
import common.check;
import std.algorithm : sort;

int main() {
    int[] a = [5, 3, 8];
    a ~= 1;
    check(a == [5, 3, 8, 1]);
    check(a.length == 4 && a[$ - 1] == 1);             // $ is the length

    int[] slice = a[1 .. 3];                           // a view: no copy
    slice[0] = 99;
    check(a[1] == 99);
    int[] copy = a.dup;
    copy[0] = 0;
    check(a[0] == 5);
    check(a[0 .. 0].length == 0);

    int[4] fixed = [1, 2, 3, 4];                       // fixed length: a value, copied whole
    int[4] other = fixed;
    other[0] = 100;
    check(fixed[0] == 1);

    fixed[] += 10;
    check(fixed == [11, 12, 13, 14]);
    int[3] x = [1, 2, 3], y = [4, 5, 6], z;
    z[] = x[] * y[] + 1;
    check(z == [5, 11, 19]);

    auto grid = new int[][](2, 3);
    grid[1][2] = 7;
    check(grid == [[0, 0, 0], [0, 0, 7]]);

    a.sort();
    check(a == [1, 5, 8, 99]);
    a.length = 2;
    check(a == [1, 5]);
    immutable int[] constant = [1, 2];
    static assert(!__traits(compiles, constant[0] = 3));    // the compiler refuses to change it
    check(constant.length == 2);
    checkThrows!Error(cast(void) a[a.length]);
    return done();
}
