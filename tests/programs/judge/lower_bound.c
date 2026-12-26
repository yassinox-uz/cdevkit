/* The first position whose value is at least x, in a sorted array (n + 1 if there is none). */
#include <stdio.h>
#include <stdlib.h>

static int lower_bound(const int *a, int n, int x) {
    int lo = 0, hi = n;                     /* the answer is always in [lo, hi] */
    while (lo < hi) {
        int mid = lo + (hi - lo) / 2;
        if (a[mid] < x) lo = mid + 1;
        else hi = mid;
    }
    return lo;
}

int main(void) {
    int n, q;
    if (scanf("%d %d", &n, &q) != 2) return 1;
    int *a = malloc((size_t)n * sizeof *a);
    if (!a) return 1;
    for (int i = 0; i < n; i++)
        if (scanf("%d", &a[i]) != 1) return 1;
    while (q-- > 0) {
        int x;
        if (scanf("%d", &x) != 1) return 1;
        printf("%d\n", lower_bound(a, n, x) + 1);
    }
    free(a);
    return 0;
}
