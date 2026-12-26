/* 07_usaco_io.d: file input and output as USACO asks, the same problem as cpp/09_usaco_io.cpp.
   It reads 07_usaco_io.in and writes 07_usaco_io.out. In the launcher, put the sample in the
   Input box and press F5: the launcher writes the .in file and shows the .out file. */
module usaco_io;

import std.stdio;

void main() {
    auto input = File("07_usaco_io.in");
    auto output = File("07_usaco_io.out", "w");
    int t;
    input.readf(" %d", &t);
    foreach (_; 0 .. t) {
        int n;
        input.readf(" %d", &n);
        bool[long] seen;                // an associative array used as a set
        foreach (i; 0 .. n) {
            long x;
            input.readf(" %d", &x);
            seen[x] = true;
        }
        output.writeln(seen.length);
    }
}
