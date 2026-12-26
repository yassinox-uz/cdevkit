// Dijkstra with std::priority_queue.
#include <functional>
#include <iostream>
#include <limits>
#include <queue>
#include <utility>
#include <vector>

int main() {
    using Edge = std::pair<long long, int>;                // (distance, city)
    int n, m;
    std::cin >> n >> m;
    std::vector<std::vector<Edge>> roads(n + 1);
    while (m-- > 0) {
        int a, b;
        long long w;
        std::cin >> a >> b >> w;
        roads[a].push_back({w, b});
        roads[b].push_back({w, a});
    }
    constexpr long long far = std::numeric_limits<long long>::max();
    std::vector<long long> dist(n + 1, far);
    std::priority_queue<Edge, std::vector<Edge>, std::greater<Edge>> todo;
    dist[1] = 0;
    todo.push({0, 1});
    while (!todo.empty()) {
        auto [d, u] = todo.top();
        todo.pop();
        if (d > dist[u]) continue;
        for (auto [w, v] : roads[u])
            if (d + w < dist[v]) {
                dist[v] = d + w;
                todo.push({dist[v], v});
            }
    }
    for (int i = 1; i <= n; i++) std::cout << (dist[i] == far ? -1 : dist[i]) << (i == n ? '\n' : ' ');
}
