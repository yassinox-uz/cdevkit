// The largest of every window with std.range's slide.
import std.algorithm : map, maxElement;
import std.range : slide;
import std.stdio;

void main() {
    int n, k;
    readf(" %d %d", &n, &k);
    auto a = new int[n];
    foreach (ref x; a) readf(" %d", &x);
    writefln("%(%s %)", a.slide(k).map!(w => w.maxElement));
}
