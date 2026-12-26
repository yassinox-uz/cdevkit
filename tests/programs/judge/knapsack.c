/* 0/1 knapsack: the best total value within a weight limit, each item used at most once. */
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    int n, limit;
    if (scanf("%d %d", &n, &limit) != 2) return 1;
    long long *best = calloc((size_t)limit + 1, sizeof *best);
    if (!best) return 1;
    for (int i = 0; i < n; i++) {
        int weight, value;
        if (scanf("%d %d", &weight, &value) != 2) return 1;
        for (int w = limit; w >= weight; w--)          /* downwards, so the item is not reused */
            if (best[w - weight] + value > best[w]) best[w] = best[w - weight] + value;
    }
    printf("%lld\n", best[limit]);
    free(best);
    return 0;
}
