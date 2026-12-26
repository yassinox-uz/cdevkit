// Who owns what: unique_ptr, shared_ptr, weak_ptr and a deleter.
#include "check.h"
#include <memory>
#include <utility>

struct Tracked {
    static int alive;
    int value;
    explicit Tracked(int v) : value(v) { alive++; }
    Tracked(const Tracked&) = delete;
    Tracked& operator=(const Tracked&) = delete;
    ~Tracked() { alive--; }
};
int Tracked::alive = 0;

struct Person {
    std::shared_ptr<Person> child;
    std::weak_ptr<Person> parent;                      // a shared_ptr here would never be freed
    int* freed;
    explicit Person(int* f) : freed(f) {}
    ~Person() { ++*freed; }
};

int main() {
    {
        auto a = std::make_unique<Tracked>(1);
        CHECK(Tracked::alive == 1);
        auto b = std::move(a);                         // the owner changes, the object stays
        CHECK(!a && b->value == 1);
        b = std::make_unique<Tracked>(2);              // the old one is deleted
        CHECK(Tracked::alive == 1 && b->value == 2);
    }
    CHECK(Tracked::alive == 0);

    std::weak_ptr<Tracked> watcher;
    {
        auto first = std::make_shared<Tracked>(3);
        auto second = first;
        watcher = first;
        CHECK(first.use_count() == 2);
        first.reset();
        CHECK(Tracked::alive == 1 && second->value == 3);
        CHECK(watcher.lock() == second);
    }
    CHECK(watcher.expired());
    CHECK(watcher.lock() == nullptr);

    int freed = 0;
    {
        auto parent = std::make_shared<Person>(&freed), child = std::make_shared<Person>(&freed);
        parent->child = child;
        child->parent = parent;
        CHECK(child->parent.lock() == parent);
    }
    CHECK(freed == 2);

    int closed = 0;
    {
        auto close = [&closed](int*) { closed++; };
        int resource = 0;
        std::unique_ptr<int, decltype(close)> handle(&resource, close);
    }
    CHECK(closed == 1);
    return check_done();
}
