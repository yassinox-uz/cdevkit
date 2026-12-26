// Fibonacci by powers of the matrix [[1, 1], [1, 0]].
#include <array>
#include <cstdint>
#include <iostream>

constexpr std::uint64_t mod = 1'000'000'007;
using Matrix = std::array<std::array<std::uint64_t, 2>, 2>;

constexpr Matrix operator*(const Matrix& a, const Matrix& b) {
    Matrix c{};
    for (int i = 0; i < 2; i++)
        for (int j = 0; j < 2; j++) c[i][j] = (a[i][0] * b[0][j] + a[i][1] * b[1][j]) % mod;
    return c;
}

int main() {
    std::uint64_t n;
    while (std::cin >> n) {
        Matrix result{{{1, 0}, {0, 1}}}, power{{{1, 1}, {1, 0}}};
        for (; n; n /= 2) {
            if (n % 2) result = result * power;
            power = power * power;
        }
        std::cout << result[0][1] << '\n';
    }
}
