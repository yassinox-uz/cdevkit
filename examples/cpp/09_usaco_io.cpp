// 09_usaco_io.cpp: a USACO-style solution, which reads 09_usaco_io.in and writes 09_usaco_io.out
// instead of the keyboard and the screen. (USACO asked for this until December 2020, and many
// training pages still do.) For each test case it prints how many different numbers there are.
//
// Press F5 with the sample pasted in the Input box: the launcher sees the freopen calls, writes
// the box to 09_usaco_io.in in build/files/09_usaco_io/, runs the program there and shows
// 09_usaco_io.out in the Output panel. With the box empty it uses 09_usaco_io.in next to this file.
// "Check against expected output" compares the .out file with 09_usaco_io.out next to this file,
// which is never overwritten.
// Standard: C++11 or newer.
#include <iostream>
#include <set>
#include <string>
#include <cstdio>
#include <cstdlib>

void setIO(const std::string& name) {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    if (!std::freopen((name + ".in").c_str(), "r", stdin)) {
        std::cerr << "cannot open " << name << ".in\n";
        std::exit(1);
    }
    if (!std::freopen((name + ".out").c_str(), "w", stdout)) {
        std::cerr << "cannot write " << name << ".out\n";
        std::exit(1);
    }
}

int main() {
    setIO("09_usaco_io");
    int t;
    std::cin >> t;
    while (t--) {
        int n;
        std::cin >> n;
        std::set<long long> seen;
        for (int i = 0; i < n; ++i) {
            long long x;
            std::cin >> x;
            seen.insert(x);
        }
        std::cout << seen.size() << '\n';
    }
    return 0;
}
