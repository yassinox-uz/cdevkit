// Sums of many ranges with cumulativeFold.
import std.algorithm : cumulativeFold, map;
import std.array : array, split;
import std.conv : to;
import std.stdio;

void main() {
    int n, q;
    readf(" %d %d\n", &n, &q);
    long[] prefix = 0L ~ readln().split.map!(to!long).cumulativeFold!((a, b) => a + b).array;
    foreach (_; 0 .. q) {
        int l, r;
        readf(" %d %d", &l, &r);
        writeln(prefix[r] - prefix[l - 1]);
    }
}
