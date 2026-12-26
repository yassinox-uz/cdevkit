/* Strings by hand and with <string.h>. */
#include "check.h"
#include <ctype.h>
#include <stdlib.h>
#include <string.h>

static void reverse(char *s) {
    for (size_t i = 0, j = strlen(s); i + 1 < j; i++) {
        char c = s[i];
        s[i] = s[--j];
        s[j] = c;
    }
}

static int is_palindrome(const char *s) {
    size_t i = 0, j = strlen(s);
    while (i < j) {
        if (!isalnum((unsigned char)s[i])) i++;
        else if (!isalnum((unsigned char)s[j - 1])) j--;
        else if (tolower((unsigned char)s[i++]) != tolower((unsigned char)s[--j])) return 0;
    }
    return 1;
}

/* A new string, to be freed by the caller; NULL without memory. */
static char *join(const char *a, const char *b) {
    size_t n = strlen(a), m = strlen(b);
    char *out = malloc(n + m + 1);
    if (!out) return NULL;
    memcpy(out, a, n);
    memcpy(out + n, b, m + 1);
    return out;
}

int main(void) {
    char word[] = "stressed", one[] = "x", empty[] = "";
    reverse(word);
    reverse(one);
    reverse(empty);
    CHECK(strcmp(word, "desserts") == 0);
    CHECK(strcmp(one, "x") == 0);
    CHECK(empty[0] == '\0');

    CHECK(is_palindrome("A man, a plan, a canal: Panama"));
    CHECK(is_palindrome(""));
    CHECK(!is_palindrome("ab"));

    char *text = join("data", "base");
    CHECK(text && strcmp(text, "database") == 0);
    free(text);

    char csv[] = "10,20,,30";
    int sum = 0, parts = 0;
    for (char *p = strtok(csv, ","); p; p = strtok(NULL, ",")) {
        sum += atoi(p);
        parts++;
    }
    CHECK(sum == 60);
    CHECK(parts == 3);                    /* strtok skips the empty field */

    char small[6], *big = join("over", "flow");
    int needed = big ? snprintf(small, sizeof small, "%s", big) : 0;
    free(big);
    CHECK(needed == 8);                   /* the length it wanted */
    CHECK(strcmp(small, "overf") == 0);   /* what fitted, with its \0 */

    char *end;
    CHECK(strtol("ff rest", &end, 16) == 255);
    CHECK(strcmp(end, " rest") == 0);
    CHECK(sizeof "abc" == 4);
    return check_done();
}
