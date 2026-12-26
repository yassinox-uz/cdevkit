/* 03_ranges.d: ranges, D's way to chain steps on a sequence, like C++20's views and Python's
   generators. x.f(y) is the same call as f(x, y), so the steps read from left to right. */
module ranges;

import std.algorithm;
import std.array : array, split;
import std.range : iota, retro, take;
import std.stdio;
import std.string : toLower;

void main() {
    auto squares = iota(1, 11).filter!(x => x % 2 == 0).map!(x => x * x);
    writefln("squares of even numbers: %(%s %)", squares);
    writeln("their sum: ", squares.sum);

    auto words = "the quick brown fox jumps over the lazy dog".split;
    words.sort!((a, b) => a.length != b.length ? a.length < b.length : a < b);
    writefln("by length: %(%s %)", words.uniq);

    int[dchar] letters;
    foreach (dchar c; "Hello, World".toLower) letters[c]++;
    writeln("letters l: ", letters['l'], ", o: ", letters['o']);
    writefln("countdown: %(%s, %)", iota(1, 100).take(5).retro);
}
