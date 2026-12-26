/* Functions as values: qsort, a table of operations, a callback with its own data. */
#include "check.h"
#include <stdlib.h>
#include <string.h>

static int ascending(const void *a, const void *b) {
    int x = *(const int *)a, y = *(const int *)b;
    return (x > y) - (x < y);             /* x - y could overflow */
}

static int descending(const void *a, const void *b) { return ascending(b, a); }

static int by_text(const void *a, const void *b) {
    return strcmp(*(const char *const *)a, *(const char *const *)b);
}

static int add(int a, int b) { return a + b; }
static int subtract(int a, int b) { return a - b; }
static int multiply(int a, int b) { return a * b; }

static void each(const int *a, size_t n, void (*visit)(int value, void *data), void *data) {
    for (size_t i = 0; i < n; i++) visit(a[i], data);
}

static void add_to_total(int value, void *data) { *(long *)data += value; }

int main(void) {
    int a[] = {3, -2147483647, 9, 0, 2147483647};
    qsort(a, 5, sizeof *a, ascending);
    CHECK(a[0] == -2147483647 && a[1] == 0 && a[4] == 2147483647);
    qsort(a, 5, sizeof *a, descending);
    CHECK(a[0] == 2147483647 && a[4] == -2147483647);

    const char *names[] = {"walter", "bjarne", "dennis"};
    qsort(names, 3, sizeof *names, by_text);
    CHECK(strcmp(names[0], "bjarne") == 0);
    CHECK(strcmp(names[2], "walter") == 0);

    const int sorted[] = {2, 3, 5, 7, 11, 13};
    int key = 11, missing = 6;
    const int *found = bsearch(&key, sorted, 6, sizeof *sorted, ascending);
    CHECK(found == sorted + 4);
    CHECK(bsearch(&missing, sorted, 6, sizeof *sorted, ascending) == NULL);

    const struct {
        char symbol;
        int (*apply)(int, int);
    } operations[] = {{'+', add}, {'-', subtract}, {'*', multiply}};
    const int expected[] = {13, 7, 30};
    for (int i = 0; i < 3; i++) CHECK(operations[i].apply(10, 3) == expected[i]);
    CHECK(operations[2].symbol == '*');

    long total = 0;
    each(sorted, 6, add_to_total, &total);
    CHECK(total == 41);
    return check_done();
}
