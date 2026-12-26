/* An array that grows: the idea behind std::vector and D's ~=. */
#include "check.h"
#include <stdlib.h>
#include <string.h>

typedef struct {
    int *data;
    size_t length, capacity;
} Array;

static int append(Array *a, int value) {
    if (a->length == a->capacity) {
        size_t capacity = a->capacity ? 2 * a->capacity : 4;
        int *data = realloc(a->data, capacity * sizeof *data);
        if (!data) return 0;              /* the old block is still valid */
        a->data = data;
        a->capacity = capacity;
    }
    a->data[a->length++] = value;
    return 1;
}

static void insert_at(Array *a, size_t index, int value) {
    if (!append(a, value)) return;
    memmove(a->data + index + 1, a->data + index, (a->length - 1 - index) * sizeof *a->data);
    a->data[index] = value;
}

int main(void) {
    Array a = {0};
    int grown = 0;
    for (int i = 0; i < 1000; i++) {
        size_t before = a.capacity;
        CHECK(append(&a, i * i));
        grown += a.capacity != before;
    }
    CHECK(a.length == 1000);
    CHECK(a.capacity == 1024);
    CHECK(grown == 9);                    /* 4, 8, 16 ... 1024: few copies for 1000 values */
    CHECK(a.data[0] == 0);
    CHECK(a.data[999] == 998001);
    insert_at(&a, 1, -7);
    CHECK(a.data[1] == -7);
    CHECK(a.data[2] == 1);
    CHECK(a.data[1000] == 998001);
    free(a.data);
    return check_done();
}
