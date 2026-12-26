/* The words of a text in small letters, the most frequent first, then in alphabetical order. */
#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    char text[64];
    int count;
} Word;

static int by_count(const void *a, const void *b) {
    const Word *x = a, *y = b;
    return x->count != y->count ? y->count - x->count : strcmp(x->text, y->text);
}

int main(void) {
    static Word words[1000];
    size_t n = 0;
    char raw[64];
    while (scanf(" %63[A-Za-z]", raw) == 1 || (scanf("%*c") != EOF && !feof(stdin) && (raw[0] = '\0', 1))) {
        if (!raw[0]) continue;
        for (char *c = raw; *c; c++) *c = (char)tolower((unsigned char)*c);
        size_t i = 0;
        while (i < n && strcmp(words[i].text, raw) != 0) i++;
        if (i == n) strcpy(words[n++].text, raw);
        words[i].count++;
        raw[0] = '\0';
    }
    qsort(words, n, sizeof *words, by_count);
    for (size_t i = 0; i < n; i++) printf("%s %d\n", words[i].text, words[i].count);
    return 0;
}
