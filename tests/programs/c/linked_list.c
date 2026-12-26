/* A singly linked list: push, find, remove, reverse, free. */
#include "check.h"
#include <stdlib.h>

typedef struct Node {
    int value;
    struct Node *next;
} Node;

static int push(Node **head, int value) {
    Node *node = malloc(sizeof *node);
    if (!node) return 0;
    *node = (Node){value, *head};
    *head = node;
    return 1;
}

/* A pointer to the pointer that leads to the node: the head needs no special case. */
static int remove_value(Node **link, int value) {
    for (; *link; link = &(*link)->next)
        if ((*link)->value == value) {
            Node *gone = *link;
            *link = gone->next;
            free(gone);
            return 1;
        }
    return 0;
}

static void reverse(Node **head) {
    Node *done = NULL;
    while (*head) {
        Node *node = *head;
        *head = node->next;
        node->next = done;
        done = node;
    }
    *head = done;
}

/* The values as one number, 1 -> 2 -> 3 is 123: easy to compare. */
static int digits(const Node *node) {
    int n = 0;
    for (; node; node = node->next) n = n * 10 + node->value;
    return n;
}

static void free_list(Node **head) {
    while (*head) {
        Node *next = (*head)->next;
        free(*head);
        *head = next;
    }
}

int main(void) {
    Node *list = NULL;
    reverse(&list);
    CHECK(list == NULL);
    for (int i = 5; i >= 1; i--) CHECK(push(&list, i));
    CHECK(digits(list) == 12345);
    CHECK(remove_value(&list, 1));        /* the head */
    CHECK(remove_value(&list, 3));        /* the middle */
    CHECK(remove_value(&list, 5));        /* the end */
    CHECK(!remove_value(&list, 9));
    CHECK(digits(list) == 24);
    reverse(&list);
    CHECK(digits(list) == 42);
    free_list(&list);
    CHECK(list == NULL);
    return check_done();
}
