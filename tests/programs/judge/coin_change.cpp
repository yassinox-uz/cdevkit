// The same count, with a constexpr modulus.
#include <iostream>
#include <vector>

int main() {
    constexpr int mod = 1'000'000'007;
    int n, amount;
    std::cin >> n >> amount;
    std::vector<int> ways(amount + 1);
    ways[0] = 1;
    while (n-- > 0) {
        int coin;
        std::cin >> coin;
        for (int a = coin; a <= amount; a++) ways[a] = (ways[a] + ways[a - coin]) % mod;
    }
    std::cout << ways[amount] << '\n';
}
