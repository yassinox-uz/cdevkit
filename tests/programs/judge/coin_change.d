// The same count, from the top: a function that remembers its answers.
import std.functional : memoize;
import std.stdio;

enum mod = 1_000_000_007;
int[] coins;

long ways(size_t first, int amount) {
    if (amount == 0) return 1;
    if (amount < 0 || first == coins.length) return 0;
    alias known = memoize!ways;
    return (known(first + 1, amount) + known(first, amount - coins[first])) % mod;
}

void main() {
    int n, amount;
    readf(" %d %d", &n, &amount);
    coins = new int[n];
    foreach (ref c; coins) readf(" %d", &c);
    writeln(ways(0, amount));
}
