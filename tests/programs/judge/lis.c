/* Longest strictly increasing subsequence in O(n log n).
 * tail[k] is the smallest value that can end an increasing subsequence of length k + 1. */
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    int n, length = 0;
    if (scanf("%d", &n) != 1) return 1;
    int *tail = malloc((size_t)n * sizeof *tail);
    if (!tail) return 1;
    for (int i = 0; i < n; i++) {
        int x, lo = 0, hi = length;
        if (scanf("%d", &x) != 1) return 1;
        while (lo < hi) {
            int mid = (lo + hi) / 2;
            if (tail[mid] < x) lo = mid + 1;
            else hi = mid;
        }
        tail[lo] = x;
        if (lo == length) length++;
    }
    printf("%d\n", length);
    free(tail);
    return 0;
}
