// 0/1 knapsack with one row, read backwards.
import std.algorithm : max;
import std.stdio;

void main() {
    int n, limit;
    readf(" %d %d", &n, &limit);
    auto best = new long[limit + 1];
    foreach (_; 0 .. n) {
        int weight, value;
        readf(" %d %d", &weight, &value);
        foreach_reverse (w; weight .. limit + 1)
            best[w] = max(best[w], best[w - weight] + value);
    }
    writeln(best[limit]);
}
