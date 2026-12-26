// Two numbers that add up to a target, in one pass, with D's built-in associative array.
import std.stdio;

void main() {
    int n;
    long target;
    readf(" %d %d", &n, &target);
    int[long] last;
    foreach (j; 1 .. n + 1) {
        long x;
        readf(" %d", &x);
        if (auto i = (target - x) in last) {
            writeln(*i, " ", j);
            return;
        }
        last[x] = j;
    }
    writeln("none");
}
