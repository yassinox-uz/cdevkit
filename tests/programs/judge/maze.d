// Fewest steps from S to E: the breadth-first search keeps whole waves of cells in an array.
import std.stdio;
import std.string : indexOf;
import std.typecons : Tuple, tuple;

void main() {
    int rows, cols;
    readf(" %d %d", &rows, &cols);
    auto grid = new string[rows];
    auto seen = new bool[][](rows, cols);
    Tuple!(int, int)[] wave;
    foreach (r, ref line; grid) {
        readf(" %s\n", &line);
        const c = line.indexOf('S');
        if (c >= 0) {
            wave ~= tuple(cast(int) r, cast(int) c);
            seen[r][c] = true;
        }
    }
    for (int steps = 0; wave.length > 0; steps++) {
        Tuple!(int, int)[] next;
        foreach (cell; wave) {
            const r = cell[0], c = cell[1];
            if (grid[r][c] == 'E') {
                writeln(steps);
                return;
            }
            foreach (move; [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
                int nr = r + move[0], nc = c + move[1];
                if (nr < 0 || nr >= rows || nc < 0 || nc >= cols) continue;
                if (grid[nr][nc] == '#' || seen[nr][nc]) continue;
                seen[nr][nc] = true;
                next ~= tuple(nr, nc);
            }
        }
        wave = next;
    }
    writeln("no way");
}
