/* The smallest test library that is still useful, for the C and C++ programs in this folder.
 *
 *     CHECK(largest(a, 5) == 9);      prints the file, the line and the text if it is false
 *     return check_done();            says how many passed; 0 if all did, 1 if not
 */
#ifndef CHECK_H
#define CHECK_H

#include <stdio.h>

static int check_total = 0, check_failed = 0;

static inline void check_that(int ok, const char *text, const char *file, int line) {
    check_total++;
    if (ok) return;
    check_failed++;
    printf("%s:%d: failed: %s\n", file, line, text);
}

static inline int check_done(void) {
    if (check_failed) printf("%d of %d checks failed\n", check_failed, check_total);
    else printf("%d checks passed\n", check_total);
    return check_failed != 0;
}

/* ... and not a name: CHECK(pair<int, int>(1, 2) == p) has a comma outside brackets. */
#define CHECK(...) check_that((__VA_ARGS__) ? 1 : 0, #__VA_ARGS__, __FILE__, __LINE__)

#endif
