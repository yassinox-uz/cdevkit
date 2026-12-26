// n! in full with std.bigint.
import std.algorithm : map, sum;
import std.array : split;
import std.bigint : BigInt;
import std.conv : to;
import std.stdio;

void main() {
    foreach (line; stdin.byLine)
        foreach (word; line.split) {
            BigInt product = 1;
            foreach (k; 2 .. word.to!int + 1) product *= k;
            const text = product.to!string;
            writeln(text, " ", text.map!(c => c - '0').sum);
        }
}
