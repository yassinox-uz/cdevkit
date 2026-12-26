/* Structs, unions, enums and designated initialisers. */
#include "check.h"
#include <stddef.h>
#include <stdint.h>
#include <string.h>

typedef enum { CIRCLE, RECTANGLE, TRIANGLE } Kind;

typedef struct {
    Kind kind;                            /* says which member of the union is in use */
    union {
        struct { double radius; } circle;
        struct { double width, height; } rectangle;
        struct { double base, height; } triangle;
    } as;
} Shape;

static double area(const Shape *s) {
    switch (s->kind) {
        case CIRCLE: return 3.0 * s->as.circle.radius * s->as.circle.radius;    /* 3 is enough here */
        case RECTANGLE: return s->as.rectangle.width * s->as.rectangle.height;
        case TRIANGLE: return s->as.triangle.base * s->as.triangle.height / 2;
    }
    return -1;
}

typedef struct {
    unsigned day : 5, month : 4, year : 12;
} Date;

struct Padded { char c; int32_t n; };

int main(void) {
    Shape shapes[] = {
        {.kind = CIRCLE, .as.circle = {2}},
        {.kind = RECTANGLE, .as.rectangle = {.height = 5, .width = 4}},
        {.kind = TRIANGLE, .as.triangle = {6, 3}},
    };
    CHECK(area(&shapes[0]) == 12.0);
    CHECK(area(&shapes[1]) == 20.0);
    CHECK(area(&shapes[2]) == 9.0);

    Shape copy = shapes[1];               /* a struct is copied whole */
    copy.as.rectangle.width = 100;
    CHECK(area(&copy) == 500.0);
    CHECK(shapes[1].as.rectangle.width == 4.0);

    int sparse[10] = {[2] = 7, [9] = 1};
    CHECK(sparse[0] == 0 && sparse[2] == 7 && sparse[9] == 1);

    Date d = {.day = 31, .month = 12, .year = 1999};
    CHECK(d.day == 31 && d.month == 12 && d.year == 1999);
    d.day = (d.day + 1) & 31;             /* five bits: 32 becomes 0 */
    CHECK(d.day == 0 && d.month == 12);

    CHECK(offsetof(struct Padded, n) == 4);
    CHECK(sizeof(struct Padded) == 8);    /* three bytes of padding after c */

    float one = 1.0f;
    uint32_t bits;
    memcpy(&bits, &one, sizeof bits);     /* the right way to look at a float's bits */
    CHECK(bits == 0x3F800000u);
    return check_done();
}
