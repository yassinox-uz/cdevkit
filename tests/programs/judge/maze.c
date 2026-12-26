/* Fewest steps from S to E in a grid where # is a wall: breadth-first search with an array queue. */
#include <stdio.h>
#include <string.h>

#define MAX 200

int main(void) {
    static char grid[MAX][MAX + 1];
    static int steps[MAX][MAX], queue[MAX * MAX];
    int rows, cols, head = 0, tail = 0;
    if (scanf("%d %d", &rows, &cols) != 2) return 1;
    memset(steps, -1, sizeof steps);
    for (int r = 0; r < rows; r++) {
        if (scanf("%200s", grid[r]) != 1) return 1;
        const char *start = strchr(grid[r], 'S');
        if (start) {
            int c = (int)(start - grid[r]);
            steps[r][c] = 0;
            queue[tail++] = r * MAX + c;
        }
    }
    const int dr[] = {1, -1, 0, 0}, dc[] = {0, 0, 1, -1};
    while (head < tail) {
        int r = queue[head] / MAX, c = queue[head] % MAX;
        head++;
        if (grid[r][c] == 'E') {
            printf("%d\n", steps[r][c]);
            return 0;
        }
        for (int k = 0; k < 4; k++) {
            int nr = r + dr[k], nc = c + dc[k];
            if (nr < 0 || nr >= rows || nc < 0 || nc >= cols) continue;
            if (grid[nr][nc] == '#' || steps[nr][nc] >= 0) continue;
            steps[nr][nc] = steps[r][c] + 1;
            queue[tail++] = nr * MAX + nc;
        }
    }
    printf("no way\n");
    return 0;
}
