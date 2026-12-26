/* Two-dimensional arrays: multiply, transpose, invert with Gauss, determinant. */
#include "check.h"
#include <math.h>
#include <string.h>

#define N 3

static void multiply(double a[N][N], double b[N][N], double out[N][N]) {
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++) {
            out[i][j] = 0;
            for (int k = 0; k < N; k++) out[i][j] += a[i][k] * b[k][j];
        }
}

/* Gauss-Jordan with the largest pivot. Returns the determinant; `inv` is only set if it is not 0. */
static double invert(double m[N][N], double inv[N][N]) {
    double a[N][N], det = 1;
    memcpy(a, m, sizeof a);
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++) inv[i][j] = i == j;
    for (int col = 0; col < N; col++) {
        int pivot = col;
        for (int r = col + 1; r < N; r++)
            if (fabs(a[r][col]) > fabs(a[pivot][col])) pivot = r;
        if (fabs(a[pivot][col]) < 1e-12) return 0;
        if (pivot != col) {
            det = -det;
            for (int j = 0; j < N; j++) {
                double t = a[col][j]; a[col][j] = a[pivot][j]; a[pivot][j] = t;
                t = inv[col][j]; inv[col][j] = inv[pivot][j]; inv[pivot][j] = t;
            }
        }
        double p = a[col][col];
        det *= p;
        for (int j = 0; j < N; j++) { a[col][j] /= p; inv[col][j] /= p; }
        for (int r = 0; r < N; r++) {
            double k = a[r][col];
            if (r == col) continue;
            for (int j = 0; j < N; j++) { a[r][j] -= k * a[col][j]; inv[r][j] -= k * inv[col][j]; }
        }
    }
    return det;
}

static int close_to(double a, double b) { return fabs(a - b) < 1e-9; }

int main(void) {
    double a[N][N] = {{2, 0, 1}, {1, 3, 2}, {1, 1, 2}}, inv[N][N], one[N][N];
    CHECK(close_to(invert(a, inv), 6));   /* 2 * (3*2 - 2*1) + 1 * (1*1 - 3*1) */
    multiply(a, inv, one);
    for (int i = 0; i < N; i++)
        for (int j = 0; j < N; j++) CHECK(close_to(one[i][j], i == j));

    double singular[N][N] = {{1, 2, 3}, {2, 4, 6}, {0, 1, 1}};
    CHECK(invert(singular, inv) == 0);

    int grid[2][3] = {{1, 2, 3}, {4, 5, 6}};
    const int *flat = &grid[0][0];
    CHECK(flat[2] == 3);
    CHECK(sizeof grid == 6 * sizeof(int));
    CHECK(sizeof grid / sizeof grid[0] == 2);
    return check_done();
}
