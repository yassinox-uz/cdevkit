// C++20: concepts, ranges, the spaceship operator, span and designated initialisers.
#include "check.h"
#include <algorithm>
#include <compare>
#include <concepts>
#include <ranges>
#include <span>
#include <string>
#include <vector>

template <typename T>
concept Number = std::integral<T> || std::floating_point<T>;

template <Number T>
T total(std::span<const T> values) {
    T sum{};
    for (T v : values) sum += v;
    return sum;
}

template <typename T>
constexpr bool accepted = Number<T>;

struct Version {
    int major = 0, minor = 0;
    auto operator<=>(const Version&) const = default;  // <, <=, ==, >=, > all at once
};

struct Person {
    std::string name;
    int age;
};

consteval int square(int x) { return x * x; }          // only at compile time

int main() {
    CHECK(accepted<int> && accepted<double> && !accepted<std::string>);
    const std::vector<int> v{1, 2, 3, 4, 5, 6};
    CHECK(total<int>(v) == 21);
    CHECK(total<int>(std::span(v).subspan(1, 2)) == 5);

    std::vector<int> out;
    for (int x : v | std::views::filter([](int x) { return x % 2 == 0; })
                   | std::views::transform([](int x) { return x * x; }) | std::views::reverse)
        out.push_back(x);
    CHECK(out == std::vector<int>{36, 16, 4});

    int sum = 0;
    for (int x : std::views::iota(1) | std::views::take(100)) sum += x;
    CHECK(sum == 5050);

    std::vector<Person> people{{"Zoe", 31}, {"Ada", 36}, {"Bob", 5}};
    std::ranges::sort(people, {}, &Person::age);       // no comparison to write: sort by a member
    CHECK(people.front().name == "Bob" && people.back().name == "Ada");
    CHECK(std::ranges::any_of(people, [](const Person& p) { return p.name == "Zoe"; }));

    CHECK(Version{1, 9} < Version{1, 10});
    CHECK(Version{.major = 2} > Version{1, 99});
    CHECK(Version{1, 2} == Version{1, 2});
    CHECK((1 <=> 2) < 0);
    static_assert(square(12) == 144);
    CHECK(std::string("example.d").ends_with(".d"));
    return check_done();
}
