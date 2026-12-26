"""Starter files for the launcher's New file (Ctrl+N).

Each template is a ready-to-run program: the launcher writes it next to the open
folder (or the current file), selects it, and F5 runs it straight away.
Pure Python: tested in tests/test_core.py.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from . import dlang, languages


@dataclass(frozen=True)
class Template:
    key: str
    title: str
    lang: str            # "c", "cpp" or "d"
    description: str
    body: str
    extra: dict = field(default_factory=dict)    # other files to write next to it: suffix -> text


# Several test cases: t, then for each one n and n numbers. The answer is each sum.
SAMPLE_IN = "5\n3\n8 10 5\n6\n4 6 4 4 6 4\n3\n0 1 0\n2\n1 2\n3\n10 9 9\n"
SAMPLE_OUT = "23\n28\n1\n3\n28\n"

TEMPLATES: list[Template] = [
    Template("cpp_hello", "C++ program", "cpp", "main() with iostream, ready to print and read.",
             """#include <iostream>
#include <string>

int main() {
    std::string name;
    std::cout << "What is your name? ";
    std::getline(std::cin, name);
    std::cout << "Hello, " << (name.empty() ? "world" : name) << "!\\n";
    return 0;
}
"""),
    Template("c_hello", "C program", "c", "main() with stdio, reads two numbers and adds them.",
             """#include <stdio.h>

int main(void) {
    int a = 0, b = 0;
    printf("Two whole numbers: ");
    if (scanf("%d %d", &a, &b) != 2) {
        printf("I need two numbers.\\n");
        return 1;
    }
    printf("%d + %d = %d\\n", a, b, a + b);
    return 0;
}
"""),
    Template("d_hello", "D program", "d", "main() with std.stdio, reads a name and greets it.",
             """import std.array : empty;
import std.stdio;
import std.string : strip;

void main() {
    write("What is your name? ");
    string name = readln().strip();
    writeln("Hello, ", name.empty ? "world" : name, "!");
}
"""),
    Template("cpp_contest", "Competitive programming (C++)", "cpp",
             "Fast input/output and several test cases. Comes with a .in file and a .out answer for Check mode.",
             """#include <bits/stdc++.h>
using namespace std;

// Read t test cases; for each, n numbers, and print their sum.
void solve() {
    int n;
    cin >> n;
    long long sum = 0;
    for (int i = 0; i < n; i++) {
        long long x;
        cin >> x;
        sum += x;
    }
    cout << sum << '\\n';
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    int t = 1;
    cin >> t;
    while (t--) solve();
    return 0;
}
""", {".in": "2\n3\n1 2 3\n4\n10 20 30 40\n", ".out": "6\n100\n"}),
    Template("c_contest", "Competitive programming (C)", "c",
             "scanf/printf and several test cases. Comes with a .in file and a .out answer for Check mode.",
             """#include <stdio.h>

/* Read t test cases; for each, n numbers, and print their sum. */
static void solve(void) {
    int n;
    if (scanf("%d", &n) != 1) return;
    long long sum = 0;
    for (int i = 0; i < n; i++) {
        long long x;
        if (scanf("%lld", &x) != 1) return;
        sum += x;
    }
    printf("%lld\\n", sum);
}

int main(void) {
    int t = 1;
    if (scanf("%d", &t) != 1) return 0;
    while (t--) solve();
    return 0;
}
""", {".in": SAMPLE_IN, ".out": SAMPLE_OUT}),
    Template("d_contest", "Competitive programming (D)", "d",
             "readf and several test cases. Comes with a .in file and a .out answer for Check mode.",
             """import std.stdio;

// Read t test cases; for each, n numbers, and print their sum.
void solve() {
    int n;
    readf(" %d", &n);
    long total = 0;
    foreach (i; 0 .. n) {
        long x;
        readf(" %d", &x);
        total += x;
    }
    writeln(total);
}

void main() {
    int t = 1;
    readf(" %d", &t);
    while (t-- > 0) solve();
}
""", {".in": SAMPLE_IN, ".out": SAMPLE_OUT}),
    Template("cpp_usaco", "USACO, file input/output (C++)", "cpp",
             "Reads <name>.in and writes <name>.out, as USACO asks. F5 writes the Input box to <name>.in "
             "and shows <name>.out.",
             """#include <bits/stdc++.h>
using namespace std;

// USACO style: input from {{name}}.in, answer to {{name}}.out.
// (If the problem says "standard input/output", delete the setIO line in main.)
void setIO(const string& name) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    if (!freopen((name + ".in").c_str(), "r", stdin)) {
        cerr << "cannot open " << name << ".in\\n";
        exit(1);
    }
    if (!freopen((name + ".out").c_str(), "w", stdout)) {
        cerr << "cannot write " << name << ".out\\n";
        exit(1);
    }
}

// Read t test cases; for each, n numbers, and print their sum.
void solve() {
    int n;
    cin >> n;
    long long sum = 0;
    for (int i = 0; i < n; i++) {
        long long x;
        cin >> x;
        sum += x;
    }
    cout << sum << '\\n';
}

int main() {
    setIO("{{name}}");
    int t = 1;
    cin >> t;
    while (t--) solve();
    return 0;
}
""", {".in": SAMPLE_IN, ".out": SAMPLE_OUT}),
    Template("c_usaco", "USACO, file input/output (C)", "c",
             "Reads <name>.in and writes <name>.out with freopen. F5 writes the Input box to <name>.in "
             "and shows <name>.out.",
             """#include <stdio.h>
#include <stdlib.h>

/* USACO style: input from {{name}}.in, answer to {{name}}.out. */
int main(void) {
    if (!freopen("{{name}}.in", "r", stdin)) {
        perror("{{name}}.in");
        return 1;
    }
    if (!freopen("{{name}}.out", "w", stdout)) {
        perror("{{name}}.out");
        return 1;
    }
    int t = 1;
    if (scanf("%d", &t) != 1) return 1;
    while (t--) {
        int n;
        if (scanf("%d", &n) != 1) return 1;
        long long sum = 0;
        for (int i = 0; i < n; i++) {
            long long x;
            if (scanf("%lld", &x) != 1) return 1;
            sum += x;
        }
        printf("%lld\\n", sum);
    }
    return 0;
}
""", {".in": SAMPLE_IN, ".out": SAMPLE_OUT}),
    Template("d_usaco", "USACO, file input/output (D)", "d",
             "Reads <name>.in and writes <name>.out. F5 writes the Input box to <name>.in and shows <name>.out.",
             """import std.stdio;

// USACO style: input from {{name}}.in, answer to {{name}}.out.
void main() {
    auto input = File("{{name}}.in", "r");
    auto output = File("{{name}}.out", "w");
    int t = 1;
    input.readf(" %d", &t);
    while (t-- > 0) {
        int n;
        input.readf(" %d", &n);
        long total = 0;
        foreach (i; 0 .. n) {
            long x;
            input.readf(" %d", &x);
            total += x;
        }
        output.writeln(total);
    }
}
""", {".in": SAMPLE_IN, ".out": SAMPLE_OUT}),
    Template("cpp_class", "C++ class", "cpp", "A small class with a constructor, const methods and an operator<<.",
             """#include <cmath>
#include <iostream>

class Vector2 {
public:
    Vector2(double x, double y) : x_(x), y_(y) {}

    double length() const { return std::hypot(x_, y_); }
    Vector2 operator+(const Vector2& other) const { return {x_ + other.x_, y_ + other.y_}; }

    friend std::ostream& operator<<(std::ostream& out, const Vector2& v) {
        return out << "(" << v.x_ << ", " << v.y_ << ")";
    }

private:
    double x_;
    double y_;
};

int main() {
    Vector2 a{3, 4}, b{1, -2};
    std::cout << a << " + " << b << " = " << a + b << '\\n';
    std::cout << "|a| = " << a.length() << '\\n';
    return 0;
}
"""),
    Template("d_struct", "D struct", "d", "A small struct with methods, an operator and its own text form.",
             """import std.format : format;
import std.math : hypot;
import std.stdio;

struct Vector2 {
    double x;
    double y;

    double length() const { return hypot(x, y); }

    Vector2 opBinary(string op : "+")(Vector2 other) const {
        return Vector2(x + other.x, y + other.y);
    }

    string toString() const { return format("(%s, %s)", x, y); }
}

void main() {
    auto a = Vector2(3, 4), b = Vector2(1, -2);
    writeln(a, " + ", b, " = ", a + b);
    writeln("|a| = ", a.length);
}
"""),
    Template("cpp_tests", "C++ with tests (assert)", "cpp", "A function and the checks that prove it works.",
             """#include <cassert>
#include <iostream>
#include <vector>

// Returns the largest value of v (v must not be empty).
int largest(const std::vector<int>& v) {
    int best = v[0];
    for (int x : v)
        if (x > best) best = x;
    return best;
}

int main() {
    assert(largest({3, 1, 4, 1, 5}) == 5);
    assert(largest({-7}) == -7);
    assert(largest({-3, -1, -2}) == -1);
    std::cout << "All tests passed.\\n";
    return 0;
}
"""),
    Template("c_tests", "C with tests (assert)", "c", "A function and the checks that prove it works.",
             """#include <assert.h>
#include <stdio.h>

/* Returns the largest of the n values of a (n must be at least 1). */
static int largest(const int a[], int n) {
    int best = a[0];
    for (int i = 1; i < n; i++)
        if (a[i] > best) best = a[i];
    return best;
}

int main(void) {
    int digits[] = {3, 1, 4, 1, 5}, one[] = {-7}, negative[] = {-3, -1, -2};
    assert(largest(digits, 5) == 5);
    assert(largest(one, 1) == -7);
    assert(largest(negative, 3) == -1);
    printf("All tests passed.\\n");
    return 0;
}
"""),
    Template("d_tests", "D with tests (assert)", "d", "A function and the checks that prove it works.",
             """import std.stdio;

/// Returns the largest of the values.
int largest(const int[] values) {
    assert(values.length > 0, "largest() needs at least one value");
    int best = values[0];
    foreach (x; values)
        if (x > best) best = x;
    return best;
}

void main() {
    assert(largest([3, 1, 4, 1, 5]) == 5);
    assert(largest([-7]) == -7);
    assert(largest([-3, -1, -2]) == -1);
    writeln("All tests passed.");
}
"""),
    Template("c_array", "C arrays and functions", "c", "Fills an array, passes it to functions, prints min, max and mean.",
             """#include <stdio.h>

#define N 8

double mean(const int a[], int n) {
    long sum = 0;
    for (int i = 0; i < n; i++) sum += a[i];
    return (double)sum / n;
}

int main(void) {
    int a[N] = {4, 8, 15, 16, 23, 42, 7, 1};
    int lo = a[0], hi = a[0];
    for (int i = 1; i < N; i++) {
        if (a[i] < lo) lo = a[i];
        if (a[i] > hi) hi = a[i];
    }
    printf("min %d, max %d, mean %.2f\\n", lo, hi, mean(a, N));
    return 0;
}
"""),
    Template("empty_cpp", "Empty C++ file", "cpp", "Just main().", "int main() {\n    \n    return 0;\n}\n"),
    Template("empty_c", "Empty C file", "c", "Just main().", "int main(void) {\n    \n    return 0;\n}\n"),
    Template("empty_d", "Empty D file", "d", "Just main().", "void main() {\n    \n}\n"),
]
BY_KEY = {t.key: t for t in TEMPLATES}


def clean_name(name: str, lang: str) -> str:
    """'My file' -> 'My_file.cpp'; keeps a given .c/.cpp/.cc/.d extension, unless it would put
    D code in a C or C++ file, or the opposite."""
    name = name.strip()
    stem, dot, ext = name.rpartition(".")
    given = languages.detect(f"x.{ext}") if dot else None
    if given:
        name = stem
    if not given or (given == "d") != (lang == "d"):
        ext = ""
    name = re.sub(r"[^\w\-]+", "_", name).strip("_") or "main"
    return name + ("." + ext.lower() if ext else languages.LANGUAGES[lang].extension)


def create(folder: Path, name: str, key: str, overwrite: bool = False) -> list[Path]:
    """Write the template (and its extra files). Returns the files written, the source first.
    Raises FileExistsError rather than overwrite, unless asked."""
    t = BY_KEY[key]
    folder.mkdir(parents=True, exist_ok=True)
    src = folder / clean_name(name, t.lang)
    body = t.body.replace("{{name}}", src.stem)        # the USACO templates open <name>.in
    if t.lang == "d":
        body = dlang.module_line(src.stem) + body      # 2-sum.d needs a module name of its own
    files = [(src, body)] + [(src.with_suffix(suf), text) for suf, text in t.extra.items()]
    if not overwrite:
        for path, _ in files:
            if path.exists():
                raise FileExistsError(path)
    for path, text in files:
        path.write_text(text, encoding="utf-8", newline="\n")
    return [p for p, _ in files]
