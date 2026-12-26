// Topological order with a red-black tree of the tasks that are ready.
import std.container.rbtree : redBlackTree;
import std.stdio;

void main() {
    int n, m;
    readf(" %d %d", &n, &m);
    auto after = new int[][n + 1];
    auto needs = new int[n + 1];
    foreach (_; 0 .. m) {
        int a, b;
        readf(" %d %d", &a, &b);
        after[a] ~= b;
        needs[b]++;
    }
    auto ready = redBlackTree!int();
    foreach (i; 1 .. n + 1)
        if (needs[i] == 0) ready.insert(i);
    int[] order;
    while (!ready.empty) {
        const task = ready.front;
        ready.removeFront();
        order ~= task;
        foreach (b; after[task])
            if (--needs[b] == 0) ready.insert(b);
    }
    if (order.length < n) writeln("impossible");
    else writefln("%(%s %)", order);
}
