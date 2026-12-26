// Function and class templates, specialisation, variadic templates, if constexpr.
#include "check.h"
#include <cstddef>
#include <stdexcept>
#include <string>
#include <type_traits>

template <typename T>
T largest(T a, T b) { return b < a ? a : b; }

template <typename T, std::size_t Capacity>
class Stack {
public:
    void push(const T& value) {
        if (size_ == Capacity) throw std::overflow_error("full");
        items_[size_++] = value;
    }
    T pop() {
        if (size_ == 0) throw std::underflow_error("empty");
        return items_[--size_];
    }
    std::size_t size() const { return size_; }

private:
    T items_[Capacity]{};
    std::size_t size_ = 0;
};

template <typename... Args>
auto sum(Args... args) { return (args + ... + 0); }

template <typename T>
std::string kind(const T&) {
    if constexpr (std::is_integral_v<T>) return "whole";
    else if constexpr (std::is_floating_point_v<T>) return "real";
    else return "other";
}

template <typename T> struct Bits { static constexpr int value = 8 * sizeof(T); };
template <> struct Bits<bool> { static constexpr int value = 1; };

constexpr unsigned long long factorial(int n) { return n < 2 ? 1 : n * factorial(n - 1); }
static_assert(factorial(10) == 3628800);               // computed by the compiler

int main() {
    CHECK(largest(3, 7) == 7);
    CHECK(largest(std::string("pear"), std::string("apple")) == "pear");
    CHECK(largest<double>(3, 2.5) == 3.0);

    Stack<std::string, 2> s;
    s.push("a");
    s.push("b");
    bool full = false;
    try { s.push("c"); } catch (const std::overflow_error&) { full = true; }
    CHECK(full);
    CHECK(s.pop() == "b" && s.pop() == "a" && s.size() == 0);
    bool empty = false;
    try { s.pop(); } catch (const std::underflow_error&) { empty = true; }
    CHECK(empty);

    CHECK(sum(1, 2, 3, 4) == 10);
    CHECK(sum() == 0);
    CHECK(sum(1, 0.5) == 1.5);
    CHECK(kind(5) == "whole" && kind(5.0f) == "real" && kind("x") == "other");
    CHECK(Bits<char>::value == 8 && Bits<bool>::value == 1);
    return check_done();
}
