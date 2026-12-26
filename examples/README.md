# Examples

Small programs to check that the toolchain and the launcher work. Open any file in the launcher (`Ctrl+O`), pick the standard shown below and press `F5`.

![Four of the images](../docs/examples.png)

## C

| File | Minimum standard | What it tests | You should see |
|---|---|---|---|
| `c/01_hello.c` | C89 | The compiler works; which standard was used | `Hello from C!` and `__STDC_VERSION__` |
| `c/02_input_sum.c` | C99 | Program input (`scanf`) | type `4 8 15 16 23 42` in the Input box: `sum = 108`, `mean = 18` |
| `c/03_pointers_structs.c` | C99 | Pointers, arrays, structs | `best player: Linus with 95` |
| `c/04_crash_demo.c` | C99 | The launcher's crash messages | put `null`, `divide`, `recurse` or `overflow` in Arguments |
| `c/05_image_gradient.c` | C99 | Writing a binary file | `gradient.bmp`, a colour gradient |
| `c/06_image_sierpinski.c` | C99 | Random numbers, fractals | `sierpinski.bmp`, the Sierpinski triangle |
| `c/07_test_cases.c` | C99 | **Several test cases** in one input, two samples next to it | paste `07_test_cases.in` in the Input box: `5 2 1 1 1`; *Test all samples*: `✓ All 2 tests passed` |

## C++

| File | Minimum standard | What it tests | You should see |
|---|---|---|---|
| `cpp/01_hello.cpp` | C++98 | The compiler works; which standard was used | `Hello from C++!` and `__cplusplus` |
| `cpp/02_vectors_algorithms.cpp` | C++11 | `std::vector`, `std::sort`, lambdas | `sorted: 8 9 12 14 15 17 19` |
| `cpp/03_classes.cpp` | C++11 | Classes, `const`, operator overloading | `a . b = -5` |
| `cpp/04_cpp20_features.cpp` | C++20 | Concepts, ranges, `std::span` | `squares of even numbers: 4 16 36 64 100` |
| `cpp/05_cpp23_expected.cpp` | C++23 | `std::expected` (GCC 12+) | `1 / 0 failed: division by zero` |
| `cpp/06_image_mandelbrot.cpp` | C++17 | Heavy maths, optimisation | `mandelbrot.bmp` and the time taken |
| `cpp/07_image_shapes.cpp` | C++17 | Drawing lines and circles pixel by pixel | `shapes.bmp` |
| `cpp/08_max_subarray.cpp` | C++11 | **Test all samples**: three `.in` / `.out` pairs next to it | `✓ All 3 tests passed` |
| `cpp/09_usaco_io.cpp` | C++11 | **USACO file input/output**: reads `09_usaco_io.in`, writes `09_usaco_io.out` | `── 09_usaco_io.out` then `3 2 2 2 2` |

## D

These need a D compiler: the **D language** pack in the setup app.

| File | What it tests | You should see |
|---|---|---|
| `d/01_hello.d` | The compiler works; which one it is | `Hello from D!` |
| `d/02_input_sum.d` | Program input, exceptions | type `4 8 15 16 23 42` in the Input box: `sum = 108`, `mean = 18` |
| `d/03_ranges.d` | Ranges: `filter`, `map`, `sort`, `take` | `squares of even numbers: 4 16 36 64 100` |
| `d/04_structs_classes.d` | Structs are copied, classes are shared; an interface; unit tests | `first.radius = 2` |
| `d/05_image_plasma.d` | A loop on every core with `parallel` | `plasma.bmp` |
| `d/06_test_cases.d` | **Several test cases**, the problem of `c/07_test_cases.c` | *Test all samples*: `✓ All 2 tests passed` |
| `d/07_usaco_io.d` | **USACO file input/output**, the problem of `cpp/09_usaco_io.cpp` | `── 07_usaco_io.out` then `3 2 2 2 2` |

More programs, with the same 20 problems solved in C, C++ and D, are in [tests/programs](../tests/programs/README.md).

The images are saved as `.bmp` in the folder the program runs from. With the launcher, that is the folder of the source file. `.bmp` opens without extra software on Windows, macOS and Linux.

## Things worth trying

1. **The standard selector.** Open `cpp/04_cpp20_features.cpp`, choose `c++17` and run: you get errors such as `'concept' does not name a type`. Switch to `c++20` and it works.
2. **Optimisation.** Run `cpp/06_image_mandelbrot.cpp` with `-O0`, then with `-O3`, and compare the time it prints. Expect `-O3` to be several times faster.
3. **Crashes and undefined behaviour.** Run `c/04_crash_demo.c` with the argument `overflow`: it prints a meaningless number and carries on. Switch on **Stop on undefined behaviour** and run again: now it stops with an "illegal instruction" error. That switch catches bugs that would otherwise go unnoticed.
4. **Test all samples.** Open `cpp/08_max_subarray.cpp`, choose **Test all samples** in *What F5 does* and press
   `F5`: each of its three samples gets a verdict, a time and the memory it used. Now change the two
   `long long` to `int` and run again: sample 3 gives *Wrong answer* (an `int` cannot hold 4 000 000 000).
5. **Memory checks** (Linux and macOS). Run `c/04_crash_demo.c` with the argument `null`: a bare
   "segmentation fault". Switch on **Memory checks** and run again: AddressSanitizer names the line that
   read the null pointer, and a hint says what it means.
6. **Compare optimisation levels.** Open `cpp/06_image_mandelbrot.cpp`, choose **Compare optimisation levels**
   and set *Number of runs* to 3: one table with the time and size at `-O0`, `-O2` and `-O3`.
7. **USACO file input and output.** Open `cpp/09_usaco_io.cpp`, paste the contents of `09_usaco_io.in` in the
   Input box and press `F5`: the launcher writes it to `09_usaco_io.in` in `build/files/09_usaco_io/`, and
   the program's `09_usaco_io.out` appears in the Output panel. Choose **Check against expected output** with
   the Expected output box empty: it is compared with `09_usaco_io.out` next to the file, which stays as it was.
