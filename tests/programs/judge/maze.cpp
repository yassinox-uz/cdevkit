// Fewest steps from S to E with std::queue.
#include <iostream>
#include <queue>
#include <string>
#include <utility>
#include <vector>

int main() {
    int rows, cols;
    std::cin >> rows >> cols;
    std::vector<std::string> grid(rows);
    std::vector<std::vector<int>> steps(rows, std::vector<int>(cols, -1));
    std::queue<std::pair<int, int>> todo;
    for (int r = 0; r < rows; r++) {
        std::cin >> grid[r];
        if (auto c = grid[r].find('S'); c != std::string::npos) {
            steps[r][c] = 0;
            todo.push({r, static_cast<int>(c)});
        }
    }
    while (!todo.empty()) {
        auto [r, c] = todo.front();
        todo.pop();
        if (grid[r][c] == 'E') {
            std::cout << steps[r][c] << '\n';
            return 0;
        }
        for (auto [dr, dc] : {std::pair{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) {
            int nr = r + dr, nc = c + dc;
            if (nr < 0 || nr >= rows || nc < 0 || nc >= cols) continue;
            if (grid[nr][nc] == '#' || steps[nr][nc] >= 0) continue;
            steps[nr][nc] = steps[r][c] + 1;
            todo.push({nr, nc});
        }
    }
    std::cout << "no way\n";
}
