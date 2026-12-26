// The same search with std::lower_bound.
#include <algorithm>
#include <iostream>
#include <vector>

int main() {
    int n, q;
    std::cin >> n >> q;
    std::vector<int> a(n);
    for (int& x : a) std::cin >> x;
    while (q-- > 0) {
        int x;
        std::cin >> x;
        std::cout << std::lower_bound(a.begin(), a.end(), x) - a.begin() + 1 << '\n';
    }
}
