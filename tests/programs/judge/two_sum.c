/* Two numbers that add up to a target: the first pair (i, j) with i < j, smallest j first.
 * O(n^2) is enough here; the C++ and D versions use a hash table. */
#include <stdio.h>

int main(void) {
    int n;
    long long target, a[2000];
    if (scanf("%d %lld", &n, &target) != 2) return 1;
    for (int i = 0; i < n; i++)
        if (scanf("%lld", &a[i]) != 1) return 1;
    for (int j = 1; j < n; j++)
        for (int i = j - 1; i >= 0; i--)
            if (a[i] + a[j] == target) {
                printf("%d %d\n", i + 1, j + 1);
                return 0;
            }
    printf("none\n");
    return 0;
}
