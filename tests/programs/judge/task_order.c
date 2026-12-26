/* An order for tasks where each comes after those it needs, the smallest number first when there
 * is a choice; "impossible" if they need each other in a circle. */
#include <stdio.h>

#define MAX 500

int main(void) {
    static int needs[MAX + 1], before[MAX + 1][MAX + 1], order[MAX];
    int n, m, count = 0;
    if (scanf("%d %d", &n, &m) != 2) return 1;
    while (m-- > 0) {
        int a, b;                                   /* a must be done before b */
        if (scanf("%d %d", &a, &b) != 2) return 1;
        needs[b] += !before[a][b];
        before[a][b] = 1;
    }
    while (count < n) {
        int next = 0;
        for (int i = n; i >= 1; i--)
            if (needs[i] == 0) next = i;
        if (!next) {
            puts("impossible");
            return 0;
        }
        needs[next] = -1;                           /* done */
        order[count++] = next;
        for (int b = 1; b <= n; b++) needs[b] -= before[next][b];
    }
    for (int i = 0; i < n; i++) printf("%d%c", order[i], i == n - 1 ? '\n' : ' ');
    return 0;
}
