// Friend groups with a struct.
import std.array : array;
import std.range : iota;
import std.stdio;

struct Groups {
    int[] parent;
    int count;

    this(int n) {
        parent = iota(n + 1).array;
        count = n;
    }

    int find(int x) {
        while (parent[x] != x) x = parent[x] = parent[parent[x]];
        return x;
    }

    void join(int a, int b) {
        a = find(a);
        b = find(b);
        if (a == b) return;
        parent[a] = b;
        count--;
    }
}

void main() {
    int n, q;
    readf(" %d %d", &n, &q);
    auto groups = Groups(n);
    foreach (_; 0 .. q) {
        char op;
        int a, b;
        readf(" %c %d %d", &op, &a, &b);
        if (op == '+') groups.join(a, b);
        else writeln(groups.find(a) == groups.find(b) ? "yes" : "no");
    }
    writeln(groups.count);
}
