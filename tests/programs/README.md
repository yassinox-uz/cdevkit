# Test programs

96 programs in C, C++ and D. `tests/test_programs.py` builds each one the way the launcher and `cdk` do, with every
warning on (one warning is a failure), and runs it. They are also meant to be read, and opened in the launcher.

| Folder | What is in it |
|---|---|
| `judge/` | 20 problems, each solved in C, C++ and D (60 programs), with samples and answers next to them |
| `c/`, `cpp/`, `d/` | 12 programs per language, each checking one part of it. They end with `N checks passed` |
| `common/` | `check.h` and `check.d`: the few lines the self-checking programs share |

```text
cdk test tests/programs/judge/dijkstra.d      judge one solution on its samples
cdk run tests/programs/cpp/templates.cpp      run one feature program
python -m unittest tests.test_programs        run them all
```

## The problems

| Problem | Idea | Problem | Idea |
|---|---|---|---|
| `two_sum` | hash table | `union_find` | disjoint sets |
| `prefix_sums` | running totals | `coin_change` | counting ways |
| `lower_bound` | binary search | `brackets` | stack |
| `gcd_lcm` | Euclid | `fibonacci_mod` | fast powers |
| `sieve` | primes | `task_order` | topological order |
| `knapsack` | dynamic programming | `inversions` | merge sort, Fenwick tree |
| `lis` | increasing subsequence | `word_count` | text, sorting by two keys |
| `edit_distance` | dynamic programming | `n_queens` | backtracking |
| `maze` | breadth-first search | `big_factorial` | big numbers |
| `dijkstra` | shortest paths | `window_max` | sliding window |

The three solutions often use different methods on purpose, so an error in one shows up against the others. The
answers were computed by separate Python programs, most of them by brute force.

## Adding one

- A problem: `judge/name.c`, `.cpp` and `.d`, then `name.in` / `name.out`, `name.2.in` / `name.2.out`... At least two samples.
- A feature program: a file in `c/`, `cpp/` or `d/` that uses `CHECK(...)` / `check(...)` and returns `check_done()` / `done()`.

C stays at C17 and C++ at C++17 (C++20 for the files listed in `CPP20` in `test_programs.py`), so GCC 11 builds them.
