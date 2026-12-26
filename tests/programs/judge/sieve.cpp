// Sieve of Eratosthenes with std::vector<bool>, one bit per number.
#include <iostream>
#include <vector>

int main() {
    int n;
    std::cin >> n;
    std::vector<bool> composite(n + 1);
    int count = 0, largest = 0;
    long long sum = 0;
    for (int p = 2; p <= n; p++) {
        if (composite[p]) continue;
        count++;
        sum += p;
        largest = p;
        for (long long m = 1LL * p * p; m <= n; m += p) composite[m] = true;
    }
    std::cout << count << ' ' << sum << ' ' << largest << '\n';
}
