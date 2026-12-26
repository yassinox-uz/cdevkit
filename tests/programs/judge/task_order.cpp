// Topological order (Kahn's algorithm) with a std::set of the tasks that are ready.
#include <iostream>
#include <set>
#include <vector>

int main() {
    int n, m;
    std::cin >> n >> m;
    std::vector<std::vector<int>> after(n + 1);
    std::vector<int> needs(n + 1);
    while (m-- > 0) {
        int a, b;
        std::cin >> a >> b;
        after[a].push_back(b);
        needs[b]++;
    }
    std::set<int> ready;
    for (int i = 1; i <= n; i++)
        if (needs[i] == 0) ready.insert(i);
    std::vector<int> order;
    while (!ready.empty()) {
        int task = *ready.begin();
        ready.erase(ready.begin());
        order.push_back(task);
        for (int b : after[task])
            if (--needs[b] == 0) ready.insert(b);
    }
    if (static_cast<int>(order.size()) < n) {
        std::cout << "impossible\n";
        return 0;
    }
    for (int i = 0; i < n; i++) std::cout << order[i] << (i == n - 1 ? '\n' : ' ');
}
