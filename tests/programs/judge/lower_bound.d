// The same search with std.range's assumeSorted.
import std.range : assumeSorted;
import std.stdio;

void main() {
    int n, q;
    readf(" %d %d", &n, &q);
    auto a = new int[n];
    foreach (ref x; a) readf(" %d", &x);
    auto sorted = a.assumeSorted;
    foreach (_; 0 .. q) {
        int x;
        readf(" %d", &x);
        writeln(sorted.lowerBound(x).length + 1);    // D's lowerBound is the part below x
    }
}
