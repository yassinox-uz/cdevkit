// Sieve of Eratosthenes with iota's steps and a slice assignment for 0 and 1.
import std.stdio;

void main() {
    int n;
    readf(" %d", &n);
    auto prime = new bool[n + 2];
    prime[2 .. $] = true;
    prime[n + 1] = false;
    int count, largest;
    long sum;
    foreach (p; 2 .. n + 1) {
        if (!prime[p]) continue;
        count++;
        sum += p;
        largest = p;
        for (long m = cast(long) p * p; m <= n; m += p) prime[m] = false;
    }
    writeln(count, " ", sum, " ", largest);
}
