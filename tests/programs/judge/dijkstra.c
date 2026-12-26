/* Shortest distance from city 1 to every city, roads both ways. O(n^2) Dijkstra, no heap. */
#include <stdio.h>

#define MAX 300
#define FAR 1000000000000LL

int main(void) {
    static long long road[MAX + 1][MAX + 1], dist[MAX + 1];
    static int done[MAX + 1];
    int n, m;
    if (scanf("%d %d", &n, &m) != 2) return 1;
    for (int i = 1; i <= n; i++) {
        dist[i] = i == 1 ? 0 : FAR;
        for (int j = 1; j <= n; j++) road[i][j] = FAR;
    }
    while (m-- > 0) {
        int a, b;
        long long w;
        if (scanf("%d %d %lld", &a, &b, &w) != 3) return 1;
        if (w < road[a][b]) road[a][b] = road[b][a] = w;
    }
    for (int round = 0; round < n; round++) {
        int u = 0;
        for (int i = 1; i <= n; i++)
            if (!done[i] && (u == 0 || dist[i] < dist[u])) u = i;
        done[u] = 1;
        for (int v = 1; v <= n; v++)
            if (dist[u] + road[u][v] < dist[v]) dist[v] = dist[u] + road[u][v];
    }
    for (int i = 1; i <= n; i++)
        printf("%lld%c", dist[i] >= FAR ? -1 : dist[i], i == n ? '\n' : ' ');
    return 0;
}
