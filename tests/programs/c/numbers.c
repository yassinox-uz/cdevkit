/* What numbers do at their limits: division, conversion, rounding. */
#include "check.h"
#include <float.h>
#include <limits.h>
#include <math.h>
#include <stdint.h>

static int add_overflows(int a, int b) {
    return b > 0 ? a > INT_MAX - b : a < INT_MIN - b;    /* asked before adding: overflow is undefined */
}

int main(void) {
    CHECK(7 / 2 == 3 && 7 % 2 == 1);
    CHECK(-7 / 2 == -3 && -7 % 2 == -1);  /* towards zero, since C99 */
    CHECK(7 / 2.0 == 3.5);
    CHECK((int)3.99 == 3 && (int)-3.99 == -3);
    CHECK(lround(2.5) == 3 && lround(-2.5) == -3);

    CHECK(add_overflows(INT_MAX, 1));
    CHECK(add_overflows(INT_MIN, -1));
    CHECK(!add_overflows(INT_MAX, -1));
    CHECK((long long)INT_MAX + 1 == 2147483648LL);
    CHECK(1000000 * 1000000LL == 1000000000000LL);

    volatile double tenth = 0.1;          /* volatile: computed when the program runs */
    CHECK(tenth + 0.2 != 0.3);
    CHECK(fabs(tenth + 0.2 - 0.3) < 1e-15);
    CHECK(isnan(sqrt(-tenth)));
    CHECK(isinf(DBL_MAX * (10 * tenth + 1)));
    CHECK(sizeof(int32_t) == 4 && sizeof(int64_t) == 8);
    CHECK((unsigned char)-1 == UCHAR_MAX);
    CHECK('a' + 1 == 'b' && '7' - '0' == 7);
    CHECK(0x1F == 31 && 017 == 15);
    return check_done();
}
