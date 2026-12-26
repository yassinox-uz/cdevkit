/* In how many ways can coins make an amount? (any number of each coin, modulo 1000000007) */
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    int n, amount;
    if (scanf("%d %d", &n, &amount) != 2) return 1;
    int *ways = calloc((size_t)amount + 1, sizeof *ways);
    if (!ways) return 1;
    ways[0] = 1;
    while (n-- > 0) {
        int coin;
        if (scanf("%d", &coin) != 1) return 1;
        for (int a = coin; a <= amount; a++) ways[a] = (ways[a] + ways[a - coin]) % 1000000007;
    }
    printf("%d\n", ways[amount]);
    free(ways);
    return 0;
}
