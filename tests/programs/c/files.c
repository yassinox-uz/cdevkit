/* Text and binary files: write, append, read, seek. */
#include "check.h"
#include <stdint.h>
#include <string.h>

typedef struct { int32_t id; float score; } Record;

int main(void) {
    const char *text = "files_test.txt", *binary = "files_test.bin";
    FILE *f = fopen(text, "w");
    CHECK(f != NULL);
    if (!f) return check_done();
    fprintf(f, "first %d\nsecond %d\n", 1, 2);
    fclose(f);
    f = fopen(text, "a");
    if (f) { fputs("third 3\n", f); fclose(f); }

    char word[16];
    int number, lines = 0, sum = 0;
    f = fopen(text, "r");
    while (f && fscanf(f, "%15s %d", word, &number) == 2) {
        lines++;
        sum += number;
    }
    CHECK(lines == 3);
    CHECK(sum == 6);
    CHECK(strcmp(word, "third") == 0);
    CHECK(f && feof(f));
    if (f) fclose(f);

    Record out[3] = {{1, 0.5f}, {2, 1.5f}, {3, 2.5f}}, in = {0, 0};
    f = fopen(binary, "wb+");
    CHECK(f != NULL);
    if (!f) return check_done();
    CHECK(fwrite(out, sizeof *out, 3, f) == 3);
    CHECK(ftell(f) == (long)sizeof out);
    CHECK(fseek(f, 2 * (long)sizeof *out, SEEK_SET) == 0);
    CHECK(fread(&in, sizeof in, 1, f) == 1);
    CHECK(in.id == 3 && in.score == 2.5f);
    CHECK(fread(&in, sizeof in, 1, f) == 0);        /* nothing after the last one */
    fclose(f);

    CHECK(remove(text) == 0);
    CHECK(remove(binary) == 0);
    CHECK(fopen(text, "r") == NULL);
    return check_done();
}
