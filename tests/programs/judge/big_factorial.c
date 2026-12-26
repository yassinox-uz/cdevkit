/* n! in full, one digit per array cell, and the sum of its digits. */
#include <stdio.h>

int main(void) {
    int n;
    while (scanf("%d", &n) == 1) {
        static int digit[3000];
        int length = 1, sum = 0;
        digit[0] = 1;                                 /* the units come first */
        for (int k = 2; k <= n; k++) {
            int carry = 0;
            for (int i = 0; i < length; i++) {
                int x = digit[i] * k + carry;
                digit[i] = x % 10;
                carry = x / 10;
            }
            for (; carry; carry /= 10) digit[length++] = carry % 10;
        }
        for (int i = length - 1; i >= 0; i--) {
            putchar('0' + digit[i]);
            sum += digit[i];
        }
        printf(" %d\n", sum);
    }
    return 0;
}
