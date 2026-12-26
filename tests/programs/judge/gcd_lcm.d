// The same with std.numeric.
import std.numeric : gcd;
import std.stdio;

void main() {
    int t;
    readf(" %d", &t);
    foreach (_; 0 .. t) {
        long a, b;
        readf(" %d %d", &a, &b);
        const g = gcd(a, b);
        writeln(g, " ", a / g * b);
    }
}
