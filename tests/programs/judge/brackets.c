/* Is every bracket closed by the right one? One line of ()[]{} per test. */
#include <stdio.h>
#include <string.h>

static int balanced(const char *text) {
    char stack[1024];
    size_t depth = 0;
    for (; *text; text++) {
        const char *open = strchr("([{", *text), *close = strchr(")]}", *text);
        if (open) {
            stack[depth++] = ")]}"[open - strchr("([{", '(')];
            continue;
        }
        if (close && (depth == 0 || stack[--depth] != *text)) return 0;
    }
    return depth == 0;
}

int main(void) {
    char line[1024];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\r\n")] = '\0';
        if (*line) puts(balanced(line) ? "yes" : "no");
    }
    return 0;
}
