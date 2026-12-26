// n! in full, nine digits per element.
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <vector>

int main() {
    constexpr std::uint64_t base = 1'000'000'000;
    int n;
    while (std::cin >> n) {
        std::vector<std::uint64_t> part{1};
        for (int k = 2; k <= n; k++) {
            std::uint64_t carry = 0;
            for (auto& p : part) {
                p = p * k + carry;
                carry = p / base;
                p %= base;
            }
            if (carry) part.push_back(carry);
        }
        std::ostringstream text;
        text << part.back();
        for (auto p = part.rbegin() + 1; p != part.rend(); ++p) text << std::setw(9) << std::setfill('0') << *p;
        int sum = 0;
        for (char c : text.str()) sum += c - '0';
        std::cout << text.str() << ' ' << sum << '\n';
    }
}
