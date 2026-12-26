// Dijkstra with std.container's BinaryHeap.
import std.algorithm : map;
import std.container.binaryheap : heapify;
import std.stdio;
import std.typecons : Tuple, tuple;

alias Edge = Tuple!(long, "distance", int, "city");

void main() {
    int n, m;
    readf(" %d %d", &n, &m);
    auto roads = new Edge[][n + 1];
    foreach (_; 0 .. m) {
        int a, b;
        long w;
        readf(" %d %d %d", &a, &b, &w);
        roads[a] ~= Edge(w, b);
        roads[b] ~= Edge(w, a);
    }
    auto dist = new long[n + 1];
    dist[] = long.max;
    dist[1] = 0;
    Edge[] store = [Edge(0, 1)];
    auto todo = heapify!((a, b) => a.distance > b.distance)(store);
    while (!todo.empty) {
        const here = todo.front;
        todo.removeFront();
        if (here.distance > dist[here.city]) continue;
        foreach (road; roads[here.city]) {
            const d = here.distance + road.distance;
            if (d < dist[road.city]) {
                dist[road.city] = d;
                todo.insert(Edge(d, road.city));
            }
        }
    }
    writefln("%(%s %)", dist[1 .. $].map!(d => d == long.max ? -1 : d));
}
