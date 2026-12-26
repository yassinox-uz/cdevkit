// Longest strictly increasing subsequence, the O(n^2) way: best[i] ends at a[i].
import std.algorithm : max, maxElement;
import std.stdio;

void main() {
    int n;
    readf(" %d", &n);
    auto a = new int[n], best = new int[n];
    foreach (i, ref x; a) {
        readf(" %d", &x);
        best[i] = 1;
        foreach (j; 0 .. i)
            if (a[j] < x) best[i] = max(best[i], best[j] + 1);
    }
    writeln(best.maxElement);
}
