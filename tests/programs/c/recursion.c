/* Recursion: Hanoi, permutations, flood fill, and a small calculator. */
#include "check.h"
#include <ctype.h>
#include <string.h>

static int hanoi(int disks, int from, int to, int *height) {
    if (disks == 0) return 0;
    int spare = 3 - from - to;
    int moves = hanoi(disks - 1, from, spare, height);
    height[from]--;
    height[to]++;
    return moves + 1 + hanoi(disks - 1, spare, to, height);
}

static int permutations(char *s, size_t k, const char *wanted) {
    if (!s[k]) return strcmp(s, wanted) == 0;
    int found = 0;
    for (size_t i = k; s[i]; i++) {
        char c = s[k]; s[k] = s[i]; s[i] = c;
        found += permutations(s, k + 1, wanted);
        c = s[k]; s[k] = s[i]; s[i] = c;
    }
    return found;
}

static int fill(char map[4][6], int r, int c) {
    if (r < 0 || r >= 4 || c < 0 || c >= 5 || map[r][c] != '.') return 0;
    map[r][c] = '~';
    return 1 + fill(map, r + 1, c) + fill(map, r - 1, c) + fill(map, r, c + 1) + fill(map, r, c - 1);
}

/* sum = product {(+|-) product}, product = factor {(*|/) factor}, factor = number | (sum) | -factor */
static int sum(const char **p);

static int factor(const char **p) {
    if (**p == '-') { ++*p; return -factor(p); }
    if (**p == '(') {
        ++*p;
        int value = sum(p);
        ++*p;                             /* the closing bracket */
        return value;
    }
    int value = 0;
    while (isdigit((unsigned char)**p)) value = value * 10 + (*(*p)++ - '0');
    return value;
}

static int product(const char **p) {
    int value = factor(p);
    while (**p == '*' || **p == '/') {
        char op = *(*p)++;
        int right = factor(p);
        value = op == '*' ? value * right : value / right;
    }
    return value;
}

static int sum(const char **p) {
    int value = product(p);
    while (**p == '+' || **p == '-') {
        char op = *(*p)++;
        int right = product(p);
        value = op == '+' ? value + right : value - right;
    }
    return value;
}

static int calculate(const char *text) { return sum(&text); }

int main(void) {
    int height[3] = {10, 0, 0};
    CHECK(hanoi(10, 0, 2, height) == 1023);
    CHECK(height[0] == 0 && height[1] == 0 && height[2] == 10);

    char abcd[] = "abcd", aab[] = "aab";
    CHECK(permutations(abcd, 0, "dcba") == 1);
    CHECK(permutations(aab, 0, "aba") == 2);
    CHECK(strcmp(abcd, "abcd") == 0);     /* left as it was */

    char map[4][6] = {"..#..", ".##..", "#..#.", "...#."};
    CHECK(fill(map, 0, 0) == 3);
    CHECK(fill(map, 0, 0) == 0);          /* already filled */
    CHECK(fill(map, 3, 4) == 6);

    CHECK(calculate("2+3*4") == 14);
    CHECK(calculate("(2+3)*4") == 20);
    CHECK(calculate("100/5/2") == 10);    /* from left to right */
    CHECK(calculate("-(1-4)*-2") == -6);
    return check_done();
}
