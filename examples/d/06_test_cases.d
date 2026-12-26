/* 06_test_cases.d: several test cases in one input, the same problem as c/07_test_cases.c.
   The first line is t; each test is n, then n numbers: print the largest minus the smallest.
   " %d" with a space in front skips blanks and line ends, as scanf does.
   Choose "Test all samples": 06_test_cases.in / .out and .2.in / .2.out sit next to it. */
module test_cases;

import std.algorithm : maxElement, minElement;
import std.stdio;

void main() {
    int t;
    readf(" %d", &t);
    foreach (_; 0 .. t) {
        int n;
        readf(" %d", &n);
        auto numbers = new long[n];
        foreach (ref x; numbers) readf(" %d", &x);
        writeln(numbers.maxElement - numbers.minElement);
    }
}
