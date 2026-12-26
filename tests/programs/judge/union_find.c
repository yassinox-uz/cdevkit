/* Friend groups: "+ a b" makes a and b friends, "? a b" asks whether they are in one group.
 * Prints yes or no, and at the end the number of groups. */
#include <stdio.h>
#include <stdlib.h>

static int *parent;

static int find(int x) {
    while (parent[x] != x) x = parent[x] = parent[parent[x]];
    return x;
}

int main(void) {
    int n, q;
    if (scanf("%d %d", &n, &q) != 2) return 1;
    int groups = n;
    parent = malloc(((size_t)n + 1) * sizeof *parent);
    if (!parent) return 1;
    for (int i = 0; i <= n; i++) parent[i] = i;
    while (q-- > 0) {
        char op;
        int a, b;
        if (scanf(" %c %d %d", &op, &a, &b) != 3) return 1;
        a = find(a);
        b = find(b);
        if (op == '?') {
            puts(a == b ? "yes" : "no");
        } else if (a != b) {
            parent[a] = b;
            groups--;
        }
    }
    printf("%d\n", groups);
    free(parent);
    return 0;
}
