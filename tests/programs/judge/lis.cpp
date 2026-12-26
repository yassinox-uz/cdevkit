// Longest strictly increasing subsequence with std::lower_bound.
#include <algorithm>
#include <iostream>
#include <vector>

int main() {
    int n;
    std::cin >> n;
    std::vector<int> tail;
    for (int i = 0; i < n; i++) {
        int x;
        std::cin >> x;
        auto it = std::lower_bound(tail.begin(), tail.end(), x);
        if (it == tail.end()) tail.push_back(x);
        else *it = x;
    }
    std::cout << tail.size() << '\n';
}
