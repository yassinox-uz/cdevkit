// Balanced brackets with a final switch over an array used as a stack.
import std.stdio;
import std.string : strip;

bool balanced(string text) {
    char[] expected;
    foreach (c; text) {
        switch (c) {
            case '(': expected ~= ')'; break;
            case '[': expected ~= ']'; break;
            case '{': expected ~= '}'; break;
            case ')', ']', '}':
                if (expected.length == 0 || expected[$ - 1] != c) return false;
                expected = expected[0 .. $ - 1];
                break;
            default: break;
        }
    }
    return expected.length == 0;
}

void main() {
    foreach (line; stdin.byLineCopy)
        if (line.strip.length) writeln(balanced(line.strip) ? "yes" : "no");
}
