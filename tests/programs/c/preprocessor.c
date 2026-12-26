/* Macros: stringify, paste, variadic, X-macros, _Generic and _Static_assert (C11). */
#include "check.h"
#include <string.h>

#define COUNT(a) (sizeof(a) / sizeof *(a))
#define SQUARE(x) ((x) * (x))
#define TEXT_(x) #x
#define TEXT(x) TEXT_(x)                  /* one more step, so that x is expanded first */
#define PASTE(a, b) a##b
#define LARGER(a, b) ((a) > (b) ? (a) : (b))

/* One list, used twice: the enum and its names can never disagree. */
#define COLOURS(X) X(RED) X(GREEN) X(BLUE)
#define AS_ENUM(name) name,
#define AS_TEXT(name) #name,
enum Colour { COLOURS(AS_ENUM) COLOUR_COUNT };
static const char *const colour_names[] = {COLOURS(AS_TEXT)};

#define TYPE_NAME(x) _Generic((x), int: "int", double: "double", char *: "text", default: "other")

#define VERSION 17
_Static_assert(COLOUR_COUNT == 3, "a colour was added without its test");

#if VERSION >= 17 && defined(COUNT)
#define MODERN 1
#else
#define MODERN 0
#endif

int main(void) {
    int a[] = {4, 8, 15, 16, 23, 42};
    CHECK(COUNT(a) == 6);
    CHECK(SQUARE(1 + 2) == 9);            /* 1 + 2 * 1 + 2 = 5 without the brackets */
    CHECK(strcmp(TEXT(VERSION), "17") == 0);
    CHECK(strcmp(TEXT_(VERSION), "VERSION") == 0);
    int PASTE(val, ue) = 7;
    CHECK(value == 7);
    CHECK(LARGER(3, 8) == 8);
    CHECK(BLUE == 2);
    CHECK(strcmp(colour_names[GREEN], "GREEN") == 0);
    CHECK(COUNT(colour_names) == COLOUR_COUNT);
    char word[] = "w";
    CHECK(strcmp(TYPE_NAME(1), "int") == 0);
    CHECK(strcmp(TYPE_NAME(1.0), "double") == 0);
    CHECK(strcmp(TYPE_NAME(&word[0]), "text") == 0);
    CHECK(strcmp(TYPE_NAME(1.0f), "other") == 0);
    CHECK(MODERN);
    CHECK(__LINE__ == 48);
    return check_done();
}
