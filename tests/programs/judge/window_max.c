/* The largest value of every window of k numbers in a row, in O(n): a queue of candidates. */
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    int n, k, head = 0, tail = 0;
    if (scanf("%d %d", &n, &k) != 2) return 1;
    int *a = malloc((size_t)n * sizeof *a), *queue = malloc((size_t)n * sizeof *queue);
    if (!a || !queue) return 1;
    for (int i = 0; i < n; i++) {
        if (scanf("%d", &a[i]) != 1) return 1;
        while (tail > head && a[queue[tail - 1]] <= a[i]) tail--;    /* never the largest again */
        queue[tail++] = i;
        if (queue[head] <= i - k) head++;                            /* left the window */
        if (i >= k - 1) printf("%d%c", a[queue[head]], i == n - 1 ? '\n' : ' ');
    }
    free(a);
    free(queue);
    return 0;
}
