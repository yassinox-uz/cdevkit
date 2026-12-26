// Sums of many ranges with std::partial_sum.
#include <iostream>
#include <iterator>
#include <numeric>
#include <vector>

int main() {
    int n, q;
    std::cin >> n >> q;
    std::vector<long long> prefix(n + 1);
    for (int i = 1; i <= n; i++) std::cin >> prefix[i];
    std::partial_sum(prefix.begin(), prefix.end(), prefix.begin());
    while (q-- > 0) {
        int l, r;
        std::cin >> l >> r;
        std::cout << prefix[r] - prefix[l - 1] << '\n';
    }
}
