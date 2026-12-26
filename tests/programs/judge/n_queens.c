/* In how many ways can n queens share a board without attacking each other? */
#include <stdio.h>

/* One bit per column: taken columns, and the diagonals as they reach this row. */
static int place(unsigned all, unsigned cols, unsigned left, unsigned right) {
    if (cols == all) return 1;
    int count = 0;
    for (unsigned open = all & ~(cols | left | right); open; open &= open - 1) {
        unsigned queen = open & (~open + 1);
        count += place(all, cols | queen, (left | queen) << 1, (right | queen) >> 1);
    }
    return count;
}

int main(void) {
    int n;
    while (scanf("%d", &n) == 1) printf("%d\n", place((1u << n) - 1, 0, 0, 0));
    return 0;
}
