// N queens: every order of the columns, stopped as soon as two queens meet.
#include <cstdlib>
#include <iostream>
#include <vector>

int place(std::vector<int>& queens, int n) {
    int row = static_cast<int>(queens.size());
    if (row == n) return 1;
    int count = 0;
    for (int col = 0; col < n; col++) {
        bool safe = true;
        for (int r = 0; r < row && safe; r++)
            safe = queens[r] != col && std::abs(queens[r] - col) != row - r;
        if (!safe) continue;
        queens.push_back(col);
        count += place(queens, n);
        queens.pop_back();
    }
    return count;
}

int main() {
    int n;
    while (std::cin >> n) {
        std::vector<int> queens;
        std::cout << place(queens, n) << '\n';
    }
}
