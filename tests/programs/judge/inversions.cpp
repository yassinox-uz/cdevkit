// Inversions with a Fenwick tree over the ranks of the values.
#include <algorithm>
#include <iostream>
#include <vector>

int main() {
    int n;
    std::cin >> n;
    std::vector<int> a(n);
    for (int& x : a) std::cin >> x;
    std::vector<int> sorted = a;
    std::sort(sorted.begin(), sorted.end());
    std::vector<int> tree(n + 1);
    long long count = 0;
    for (int seen = 0; seen < n; seen++) {
        int rank = static_cast<int>(std::upper_bound(sorted.begin(), sorted.end(), a[seen]) - sorted.begin());
        int not_larger = 0;
        for (int i = rank; i > 0; i -= i & -i) not_larger += tree[i];
        count += seen - not_larger;
        for (int i = rank; i <= n; i += i & -i) tree[i]++;
    }
    std::cout << count << '\n';
}
