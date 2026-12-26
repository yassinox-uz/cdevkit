/* Fibonacci number n (up to 10^18) modulo 1000000007, by fast doubling. */
#include <stdio.h>

#define MOD 1000000007ULL

/* Puts F(n) in *f and F(n + 1) in *next. */
static void fibonacci(unsigned long long n, unsigned long long *f, unsigned long long *next) {
    if (n == 0) {
        *f = 0;
        *next = 1;
        return;
    }
    unsigned long long a, b;
    fibonacci(n / 2, &a, &b);
    unsigned long long twice = a * ((2 * b + MOD - a) % MOD) % MOD;    /* F(2k)     */
    unsigned long long after = (a * a + b * b) % MOD;                  /* F(2k + 1) */
    *f = n % 2 ? after : twice;
    *next = n % 2 ? (twice + after) % MOD : after;
}

int main(void) {
    unsigned long long n, f, next;
    while (scanf("%llu", &n) == 1) {
        fibonacci(n, &f, &next);
        printf("%llu\n", f);
    }
    return 0;
}
