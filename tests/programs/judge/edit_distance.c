/* Levenshtein distance: the fewest insertions, deletions and replacements between two words. */
#include <stdio.h>
#include <string.h>

static int min3(int a, int b, int c) {
    int m = a < b ? a : b;
    return m < c ? m : c;
}

int main(void) {
    char a[1001], b[1001];
    while (scanf("%1000s %1000s", a, b) == 2) {
        size_t n = strlen(a), m = strlen(b);
        int row[1001];
        for (size_t j = 0; j <= m; j++) row[j] = (int)j;
        for (size_t i = 1; i <= n; i++) {
            int diagonal = row[0];
            row[0] = (int)i;
            for (size_t j = 1; j <= m; j++) {
                int above = row[j];
                row[j] = min3(above + 1, row[j - 1] + 1, diagonal + (a[i - 1] != b[j - 1]));
                diagonal = above;
            }
        }
        printf("%d\n", row[m]);
    }
    return 0;
}
