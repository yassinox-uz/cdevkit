/* A hash table from words to numbers, with linked lists for the collisions. */
#include "check.h"
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define BUCKETS 16                        /* few, so that collisions do happen */

typedef struct Entry {
    char key[16];
    int value;
    struct Entry *next;
} Entry;

typedef struct {
    Entry *bucket[BUCKETS];
    int count;
} Table;

/* FNV-1a, 32 bits. */
static uint32_t hash(const char *key) {
    uint32_t h = 2166136261u;
    for (; *key; key++) h = (h ^ (unsigned char)*key) * 16777619u;
    return h;
}

/* The place of key's value; created with 0 if `create` is set, else NULL when it is missing. */
static int *lookup(Table *t, const char *key, int create) {
    Entry **slot = &t->bucket[hash(key) % BUCKETS];
    for (Entry *e = *slot; e; e = e->next)
        if (strcmp(e->key, key) == 0) return &e->value;
    if (!create) return NULL;
    Entry *e = calloc(1, sizeof *e);
    if (!e) return NULL;
    snprintf(e->key, sizeof e->key, "%s", key);
    e->next = *slot;
    *slot = e;
    t->count++;
    return &e->value;
}

static void clear(Table *t) {
    for (int i = 0; i < BUCKETS; i++)
        while (t->bucket[i]) {
            Entry *next = t->bucket[i]->next;
            free(t->bucket[i]);
            t->bucket[i] = next;
        }
    t->count = 0;
}

int main(void) {
    Table t = {0};
    CHECK(hash("") == 2166136261u);
    CHECK(hash("a") == 0xE40C292Cu);      /* a published FNV-1a value */
    CHECK(lookup(&t, "missing", 0) == NULL);

    const char *words[] = {"red", "blue", "red", "green", "red", "blue"};
    for (int i = 0; i < 6; i++) ++*lookup(&t, words[i], 1);
    CHECK(t.count == 3);
    CHECK(*lookup(&t, "red", 0) == 3);
    CHECK(*lookup(&t, "blue", 0) == 2);

    char key[16];
    for (int i = 0; i < 200; i++) {
        snprintf(key, sizeof key, "key%d", i);
        *lookup(&t, key, 1) = i;
    }
    int right = 0;
    for (int i = 0; i < 200; i++) {
        snprintf(key, sizeof key, "key%d", i);
        const int *value = lookup(&t, key, 0);
        right += value && *value == i;
    }
    CHECK(right == 200);
    CHECK(t.count == 203);
    clear(&t);
    CHECK(lookup(&t, "red", 0) == NULL);
    return check_done();
}
