// Inversions by comparing every pair: slow, but clearly right.
import std.stdio;

void main() {
    int n;
    readf(" %d", &n);
    auto a = new int[n];
    foreach (ref x; a) readf(" %d", &x);
    long count;
    foreach (j; 0 .. n)
        foreach (i; 0 .. j)
            count += a[i] > a[j];
    writeln(count);
}
