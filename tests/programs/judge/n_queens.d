// N queens with a nested function that sees the variables around it.
import std.array : split;
import std.conv : to;
import std.stdio;

int solutions(int n) {
    auto column = new bool[n], rising = new bool[2 * n], falling = new bool[2 * n];
    int count;

    void place(int row) {
        if (row == n) {
            count++;
            return;
        }
        foreach (col; 0 .. n) {
            if (column[col] || rising[row + col] || falling[row - col + n]) continue;
            column[col] = rising[row + col] = falling[row - col + n] = true;
            place(row + 1);
            column[col] = rising[row + col] = falling[row - col + n] = false;
        }
    }

    place(0);
    return count;
}

void main() {
    foreach (line; stdin.byLine)
        foreach (word; line.split) writeln(solutions(word.to!int));
}
