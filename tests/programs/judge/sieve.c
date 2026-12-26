/* Sieve of Eratosthenes: how many primes up to n, their sum, and the largest one. */
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    int n;
    if (scanf("%d", &n) != 1) return 1;
    unsigned char *composite = calloc((size_t)n + 1, 1);
    if (!composite) return 1;
    int count = 0, largest = 0;
    long long sum = 0;
    for (int p = 2; p <= n; p++) {
        if (composite[p]) continue;
        count++;
        sum += p;
        largest = p;
        for (long long m = (long long)p * p; m <= n; m += p) composite[m] = 1;
    }
    printf("%d %lld %d\n", count, sum, largest);
    free(composite);
    return 0;
}
