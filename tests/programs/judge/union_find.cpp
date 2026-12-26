// Friend groups with a small class: union by size and path compression.
#include <iostream>
#include <numeric>
#include <utility>
#include <vector>

class Groups {
public:
    explicit Groups(int n) : parent_(n + 1), size_(n + 1, 1), count_(n) {
        std::iota(parent_.begin(), parent_.end(), 0);
    }
    int find(int x) { return parent_[x] == x ? x : parent_[x] = find(parent_[x]); }
    void join(int a, int b) {
        a = find(a), b = find(b);
        if (a == b) return;
        if (size_[a] < size_[b]) std::swap(a, b);
        parent_[b] = a;
        size_[a] += size_[b];
        count_--;
    }
    int count() const { return count_; }

private:
    std::vector<int> parent_, size_;
    int count_;
};

int main() {
    int n, q;
    std::cin >> n >> q;
    Groups groups(n);
    while (q-- > 0) {
        char op;
        int a, b;
        std::cin >> op >> a >> b;
        if (op == '+') groups.join(a, b);
        else std::cout << (groups.find(a) == groups.find(b) ? "yes\n" : "no\n");
    }
    std::cout << groups.count() << '\n';
}
