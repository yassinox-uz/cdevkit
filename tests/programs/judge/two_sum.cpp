// Two numbers that add up to a target, in one pass: remember where each value was seen last.
#include <iostream>
#include <unordered_map>

int main() {
    int n;
    long long target;
    std::cin >> n >> target;
    std::unordered_map<long long, int> last;
    for (int j = 1; j <= n; j++) {
        long long x;
        std::cin >> x;
        if (auto it = last.find(target - x); it != last.end()) {
            std::cout << it->second << ' ' << j << '\n';
            return 0;
        }
        last[x] = j;
    }
    std::cout << "none\n";
}
