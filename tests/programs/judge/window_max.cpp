// The largest of every window with a std::multiset: add one, take one out.
#include <iostream>
#include <set>
#include <vector>

int main() {
    int n, k;
    std::cin >> n >> k;
    std::vector<int> a(n);
    std::multiset<int> window;
    for (int i = 0; i < n; i++) {
        std::cin >> a[i];
        window.insert(a[i]);
        if (i >= k) window.erase(window.find(a[i - k]));
        if (i >= k - 1) std::cout << *window.rbegin() << (i == n - 1 ? '\n' : ' ');
    }
}
