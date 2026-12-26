// Fibonacci by matrix powers, with an overloaded operator.
import std.array : split;
import std.conv : to;
import std.stdio;

enum ulong mod = 1_000_000_007;

struct Matrix {
    ulong[2][2] cell;

    Matrix opBinary(string op : "*")(Matrix other) const {
        Matrix product;
        foreach (i; 0 .. 2)
            foreach (j; 0 .. 2)
                product.cell[i][j] = (cell[i][0] * other.cell[0][j] + cell[i][1] * other.cell[1][j]) % mod;
        return product;
    }
}

void main() {
    foreach (line; stdin.byLine)
        foreach (word; line.split) {
            auto result = Matrix([[1, 0], [0, 1]]), power = Matrix([[1, 1], [1, 0]]);
            for (auto n = word.to!ulong; n > 0; n /= 2) {
                if (n % 2) result = result * power;
                power = power * power;
            }
            writeln(result.cell[0][1]);
        }
}
