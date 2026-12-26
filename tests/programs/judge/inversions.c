/* How many pairs are in the wrong order? Counted while merge sorting. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static long long sort_and_count(int *a, int *tmp, int n) {
    if (n < 2) return 0;
    int half = n / 2, i = 0, j = half, k = 0;
    long long count = sort_and_count(a, tmp, half) + sort_and_count(a + half, tmp, n - half);
    while (i < half && j < n) {
        if (a[j] < a[i]) {
            count += half - i;                  /* a[j] jumps over everything left in the first half */
            tmp[k++] = a[j++];
        } else {
            tmp[k++] = a[i++];
        }
    }
    while (i < half) tmp[k++] = a[i++];
    while (j < n) tmp[k++] = a[j++];
    memcpy(a, tmp, (size_t)n * sizeof *a);
    return count;
}

int main(void) {
    int n;
    if (scanf("%d", &n) != 1) return 1;
    int *a = malloc((size_t)n * sizeof *a), *tmp = malloc((size_t)n * sizeof *tmp);
    if (!a || !tmp) return 1;
    for (int i = 0; i < n; i++)
        if (scanf("%d", &a[i]) != 1) return 1;
    printf("%lld\n", sort_and_count(a, tmp, n));
    free(a);
    free(tmp);
    return 0;
}
