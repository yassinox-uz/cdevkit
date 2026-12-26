// std::string, std::string_view and string streams.
#include "check.h"
#include <algorithm>
#include <sstream>
#include <string>
#include <string_view>
#include <vector>

std::vector<std::string> split(const std::string& text, char separator) {
    std::vector<std::string> parts;
    std::istringstream in(text);
    for (std::string part; std::getline(in, part, separator);) parts.push_back(part);
    return parts;
}

std::string_view trim(std::string_view text) {
    const auto first = text.find_first_not_of(" \t\n");
    if (first == std::string_view::npos) return {};
    return text.substr(first, text.find_last_not_of(" \t\n") - first + 1);
}

std::string caesar(std::string text, int by) {
    for (char& c : text) {
        if (c >= 'a' && c <= 'z') c = static_cast<char>('a' + (c - 'a' + by + 26) % 26);
        if (c >= 'A' && c <= 'Z') c = static_cast<char>('A' + (c - 'A' + by + 26) % 26);
    }
    return text;
}

int main() {
    std::string s = "hello";
    s += " world";
    s[0] = 'H';
    CHECK(s == "Hello world" && s.size() == 11);
    CHECK(s.substr(6) == "world");
    CHECK(s.find("wor") == 6);
    CHECK(s.find('z') == std::string::npos);
    s.replace(0, 5, "Bye");
    CHECK(s == "Bye world");
    CHECK(std::string(3, '-') == "---");
    CHECK(std::string("abc") < std::string("abd"));

    CHECK(split("a,b,,c", ',') == std::vector<std::string>{"a", "b", "", "c"});
    CHECK(trim("  two words \n") == "two words");
    CHECK(trim("   ").empty());
    CHECK(caesar("Xyz, abc!", 3) == "Abc, def!");
    CHECK(caesar(caesar("Round Trip", 7), -7) == "Round Trip");

    CHECK(std::stoi("42") + std::stod("0.5") == 42.5);
    CHECK(std::to_string(-7) == "-7");
    int day, month;
    char slash;
    std::istringstream date("24/12");
    CHECK(date >> day >> slash >> month && day == 24 && month == 12);
    std::ostringstream out;
    out << 1 << ' ' << 2.5 << ' ' << std::boolalpha << true;
    CHECK(out.str() == "1 2.5 true");
    CHECK(std::string(R"(C:\new)").size() == 6);       // raw string: \n is two characters
    return check_done();
}
