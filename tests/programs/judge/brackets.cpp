// Balanced brackets with std::stack.
#include <iostream>
#include <stack>
#include <string>

bool balanced(const std::string& text) {
    const std::string open = "([{", close = ")]}";
    std::stack<char> expected;
    for (char c : text) {
        if (auto i = open.find(c); i != std::string::npos) {
            expected.push(close[i]);
        } else if (close.find(c) != std::string::npos) {
            if (expected.empty() || expected.top() != c) return false;
            expected.pop();
        }
    }
    return expected.empty();
}

int main() {
    std::string line;
    while (std::cin >> line) std::cout << (balanced(line) ? "yes\n" : "no\n");
}
