/* 07_test_cases.c: several test cases in one input, the way most contest problems give them.
   The first line is t, the number of tests; each test is n, then n numbers. For each test it
   prints the largest minus the smallest number.
   In the launcher, paste the whole sample in the Input box (blank lines between the tests are
   fine: scanf skips them) and press F5. Or choose "Test all samples": 07_test_cases.in / .out
   and 07_test_cases.2.in / .2.out sit next to it.
   Standard: C99 or newer. */
#include <stdio.h>

int main(void) {
    int t;
    if (scanf("%d", &t) != 1) {
        fprintf(stderr, "no input: paste the sample in the Input box\n");
        return 1;
    }
    for (int test = 0; test < t; test++) {
        int n;
        if (scanf("%d", &n) != 1 || n <= 0) {
            fprintf(stderr, "test %d: expected n, a positive number\n", test + 1);
            return 1;
        }
        long long lo = 0, hi = 0;
        for (int i = 0; i < n; i++) {
            long long x;
            if (scanf("%lld", &x) != 1) {
                fprintf(stderr, "test %d: expected %d numbers, got %d\n", test + 1, n, i);
                return 1;
            }
            if (i == 0 || x < lo) lo = x;
            if (i == 0 || x > hi) hi = x;
        }
        printf("%lld\n", hi - lo);
    }
    return 0;
}
