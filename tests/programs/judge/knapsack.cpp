// 0/1 knapsack with a table of every item and every weight.
#include <algorithm>
#include <iostream>
#include <vector>

int main() {
    int n, limit;
    std::cin >> n >> limit;
    std::vector<std::vector<long long>> best(n + 1, std::vector<long long>(limit + 1));
    for (int i = 1; i <= n; i++) {
        int weight, value;
        std::cin >> weight >> value;
        for (int w = 0; w <= limit; w++) {
            best[i][w] = best[i - 1][w];
            if (w >= weight) best[i][w] = std::max(best[i][w], best[i - 1][w - weight] + value);
        }
    }
    std::cout << best[n][limit] << '\n';
}
