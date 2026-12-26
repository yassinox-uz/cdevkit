// C++17's optional, variant, tuple, structured bindings and string conversions.
#include "check.h"
#include <any>
#include <charconv>
#include <map>
#include <optional>
#include <string>
#include <string_view>
#include <tuple>
#include <type_traits>
#include <variant>

static std::optional<int> to_int(std::string_view text) {
    int value = 0;
    auto [end, error] = std::from_chars(text.data(), text.data() + text.size(), value);
    if (error != std::errc() || end != text.data() + text.size()) return std::nullopt;
    return value;
}

using Value = std::variant<int, double, std::string>;

static std::string show(const Value& v) {
    return std::visit([](const auto& x) -> std::string {
        if constexpr (std::is_same_v<std::decay_t<decltype(x)>, std::string>) return '"' + x + '"';
        else return std::to_string(static_cast<int>(x));
    }, v);
}

static std::tuple<int, int> divide(int a, int b) { return {a / b, a % b}; }

int main() {
    CHECK(to_int("42") == 42);
    CHECK(!to_int("4x") && !to_int(""));
    CHECK(to_int("no").value_or(-1) == -1);

    Value v = 5;
    CHECK(v.index() == 0 && show(v) == "5");
    v = std::string("hi");
    CHECK(std::holds_alternative<std::string>(v) && show(v) == "\"hi\"");
    CHECK(std::get_if<int>(&v) == nullptr);
    bool wrong = false;
    try { (void)std::get<double>(v); } catch (const std::bad_variant_access&) { wrong = true; }
    CHECK(wrong);

    auto [quotient, remainder] = divide(17, 5);
    CHECK(quotient == 3 && remainder == 2);
    int q = 0;
    std::tie(q, std::ignore) = divide(9, 2);
    CHECK(q == 4);
    CHECK(std::tuple(1, 'b') < std::tuple(1, 'c'));

    int total = 0;
    for (const auto& [name, count] : std::map<std::string, int>{{"a", 1}, {"b", 2}})
        total += count * static_cast<int>(name.size());
    CHECK(total == 3);
    if (std::map<int, int> m{{1, 2}}; m.count(1)) CHECK(m[1] == 2);
    std::any anything = 3.5;
    CHECK(std::any_cast<double>(anything) == 3.5);
    return check_done();
}
