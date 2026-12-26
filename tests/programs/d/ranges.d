// Ranges: chains of steps that compute a value only when it is asked for.
import common.check;
import std.algorithm;
import std.array : array;
import std.range;
import std.typecons : tuple;

/// A range of our own: empty, front and popFront are all it takes.
struct Collatz {
    long value;
    bool finished;

    bool empty() const { return finished; }
    long front() const { return value; }
    void popFront() {
        if (value == 1) finished = true;
        else value = value % 2 ? 3 * value + 1 : value / 2;
    }
}

int main() {
    auto evens = iota(1, 11).filter!(x => x % 2 == 0).map!(x => x * x);
    check(evens.equal([4, 16, 36, 64, 100]));
    check(evens.sum == 220);

    int calls;
    auto lazily = [1, 2, 3].map!((x) { calls++; return x; });
    check(calls == 0);
    lazily.each!((x) {});
    check(calls == 3);

    check(Collatz(6).equal([6, 3, 10, 5, 16, 8, 4, 2, 1]));
    check(Collatz(27).walkLength == 112);
    check(recurrence!((a, n) => a[n - 1] + a[n - 2])(1, 1).take(8).equal([1, 1, 2, 3, 5, 8, 13, 21]));

    check(zip([1, 2, 3], ["a", "b", "c"]).array[1] == tuple(2, "b"));
    check(chain([1, 2], [3]).array == [1, 2, 3]);
    check([1, 2, 3, 4, 5].retro.stride(2).equal([5, 3, 1]));
    check(iota(7).chunks(3).map!(c => c.walkLength).equal([3, 3, 1]));
    check([3, 1, 2].dup.sort!((a, b) => a > b).release == [3, 2, 1]);
    check(cartesianProduct([1, 2], [3, 4]).walkLength == 4);
    check(iota(1, 6).reduce!((a, b) => a * b) == 120);
    check([1, 1, 2, 2, 2, 3].group.array == [tuple(1, 2u), tuple(2, 3u), tuple(3, 1u)]);
    return done();
}
