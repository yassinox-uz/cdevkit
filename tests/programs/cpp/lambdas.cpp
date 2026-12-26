// Lambdas: captures, state, generic ones, std::function.
#include "check.h"
#include <functional>
#include <map>
#include <string>
#include <utility>
#include <vector>

static std::function<int(int)> compose(std::function<int(int)> f, std::function<int(int)> g) {
    return [f = std::move(f), g = std::move(g)](int x) { return f(g(x)); };
}

int main() {
    int base = 10;
    auto by_value = [base](int x) { return base + x; };
    auto by_reference = [&base](int x) { return base + x; };
    base = 100;
    CHECK(by_value(1) == 11);
    CHECK(by_reference(1) == 101);

    auto counter = [n = 0]() mutable { return ++n; };
    counter();
    counter();
    CHECK(counter() == 3);
    auto copy = counter;                               // with its own n from now on
    CHECK(copy() == 4 && counter() == 4);

    auto twice = [](auto x) { return x + x; };
    CHECK(twice(4) == 8 && twice(std::string("ab")) == "abab");

    auto f = compose([](int x) { return x * 2; }, [](int x) { return x + 1; });
    CHECK(f(5) == 12);

    std::function<int(int)> fibonacci = [&](int n) { return n < 2 ? n : fibonacci(n - 1) + fibonacci(n - 2); };
    CHECK(fibonacci(15) == 610);

    const std::map<std::string, std::function<double(double, double)>> operations{
        {"+", std::plus<>()}, {"*", std::multiplies<>()}, {"-", [](double a, double b) { return a - b; }}};
    CHECK(operations.at("*")(6, 7) == 42);
    CHECK(operations.at("-")(1, 3) == -2);

    std::vector<std::function<int()>> later;
    for (int i = 0; i < 3; i++) later.push_back([i] { return i * i; });
    CHECK(later[0]() == 0 && later[2]() == 4);
    int (*plain)(int) = [](int x) { return -x; };      // no capture: an ordinary function pointer
    CHECK(plain(3) == -3);
    return check_done();
}
