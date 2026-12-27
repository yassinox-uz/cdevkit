# C/C++ DevKit user guide

This guide covers everything the two apps do, for version **1.9.0**. For installing, see the
[README](../README.md) and the guides in [docs/install/](install/). For how the code works inside, see
[ARCHITECTURE.md](ARCHITECTURE.md).

1. [The two apps](#1-the-two-apps)
2. [The launcher at a glance](#2-the-launcher-at-a-glance)
3. [Files and folders](#3-files-and-folders)
4. [The editor](#4-the-editor)
5. [Options](#5-options)
6. [Run modes](#6-run-modes)
7. [Testing against samples](#7-testing-against-samples)
8. [Time limit and memory](#8-time-limit-and-memory)
9. [Memory checks](#9-memory-checks)
10. [Reading errors](#10-reading-errors)
11. [Appearance](#11-appearance)
12. [Keyboard shortcuts](#12-keyboard-shortcuts)
13. [Where things are stored](#13-where-things-are-stored)
14. [Troubleshooting](#14-troubleshooting)

---

## 1. The two apps

| App | Start it with | What it is for |
|---|---|---|
| **Setup** | `setup.bat` (Windows), `setup.command` (macOS), `./setup.sh` (Linux) | Installs GCC, GDB, CMake, Git, VS Code and its extensions, sets up PATH, checks that everything works. Run it once. |
| **Launcher** | `launcher.bat`, `launcher.command`, `./launcher.sh`, or the **Open code launcher** button of the setup app | Writes, builds, runs and tests C, C++ and D programs. This is the app you use every day. |

Both share the same look and the same appearance settings.

## 2. The launcher at a glance

![The launcher](launcher.png)

From left to right:

- **Explorer** (only when a folder is open): the folder's files, with a green dot on the ones that define `main()`.
- **Options**: what to compile and how, grouped like System Settings on a Mac.
- **Editor** (top right): the current file, with colours, line numbers and error underlines.
- **Command**: the exact compiler command F5 will run.
- **Output**: what the compiler and your program print.

The **toolbar** holds, in the middle, the **activity view**: the current file, what is happening
(*Compiling...*, *Finished in 2 ms*, *All 3 tests passed*) and a thin progress bar. On the right: appearance (◐),
search (magnifier), **New**, **Build**, the **Run** button (its name follows the run mode: *Run*, *Test all*,
*Compare*...) and **Stop** (■).

When something important finishes (a build with Ctrl+B, a verdict, a test run), a short notice fades in at the
bottom of the window: *Build Succeeded*, *Wrong Answer*, *All 3 Tests Passed*.

### The mini card, beside VS Code

Click the card button in the toolbar, or press `Ctrl+Shift+M`. The window becomes a small card in the top
right corner of the screen, with the file, **Build**, **Run**, **Stop**, the standard, the run mode, **Input**
(what the program reads with `scanf` or `std::cin`) and the output.

| To | Do |
|---|---|
| Choose the file | The menu with the file's name (it lists the folder's C, C++ and D files and the recent ones), `Ctrl+O`, or drop a file on the card |
| Run on each save in VS Code | Turn on **Run again on every save** |
| Let other windows cover it | Click the pin |
| Go back to the full window | The arrows button, or `Ctrl+Shift+M` |
| Start as a card | `launcher.bat --mini`, `./launcher.sh --mini`. It also reopens as a card if you closed it as one. |

Double-clicking an error in the card opens the line in VS Code. Optimisation, warnings, arguments and the
expected output are set in the full window and apply to the card too.

## 3. Files and folders

| To | Do |
|---|---|
| Open one file | **Open** in *File*, or `Ctrl+O` |
| Open a project folder | **Folder...**, or `Ctrl+Shift+O`. The explorer appears on the left. |
| Reopen a recent file | **Recent** |
| Create a file | **New** or `Ctrl+N`, then pick a template (C, C++ or D program, competitive programming with `.in` / `.out` samples, a class, tests with `assert`...) |
| Find any file or action | `Ctrl+K` (also `Ctrl+P`): type a few letters of a file name, a run mode, a standard, an option |
| Edit in VS Code | **VS Code** in *File* or in the editor's title bar (opens at the cursor's line) |

In the explorer, click a file to make it the current one, double-click to open it in VS Code, right-click for
*Run*, *Run as* (any run mode), *Build* and *Show in file manager*. `build/`, `dist/`, hidden and empty folders
are left out; **Show other files** shows everything else, such as `.in` and `.out` samples. The tree follows the
disk: files created, renamed or deleted elsewhere appear by themselves.

## 4. The editor

The editor is meant for quick changes: fix a line, press F5. VS Code stays one click away for big projects.

- **Saving.** `Ctrl+S` saves; **F5 and Ctrl+B save for you first**. A dot and *unsaved* appear next to the
  file name while there are changes. Switching files or closing the window asks *Save / Don't save / Cancel*.
- **Following the disk.** When VS Code (or anything else) saves the file, the editor reloads it and keeps your
  place. It never throws away unsaved changes: it tells you the disk changed instead.
- **Typing help.** `Enter` keeps the indentation and adds a level after `{`; `}` steps back; brackets close
  themselves and are typed over; `Tab` / `Shift+Tab` indent a selection by 4 spaces; `Ctrl+/` comments or
  uncomments lines.
- **Suggestions (autocomplete).** After three letters of a name, a list offers the names of your file first,
  then the language's keywords and common library names (`push_back`, `printf`, `unordered_map`...). `Tab` or `Enter`
  accepts, `Esc` closes, the arrows move. `Ctrl+Space` asks for the list at any time. Nothing is suggested inside
  a `//` comment or a string. Turn it off with **Suggest names while typing** (*Editor* group).
- **Parameter hints.** Type the `(` of a call and a card appears just above the cursor (below it on the first
  lines) with the function's parameters, as in VS Code:

  ```
  int printf(const char *format, ...)
  Print formatted text: %d int, %ld long, %f double, %s string, %c char.
  ```

  The parameter you are typing is in bold and the accent colour; each `,` moves to the next one. Inside a nested
  call (`gcd(1, add(2, |`) it shows the inner function, and back outside it the outer one. For a function with
  several forms it picks the one that fits (`std::sort(first, last)` or `std::sort(first, last, comp)`) and says
  *1 of 2*. It knows about 80 library functions (stdio, stdlib, string, math, `<algorithm>`, `<numeric>`, and
  container members such as `push_back`, `substr`, `at`) and every function defined or declared in your file,
  with *defined on line 12*. It goes away after the closing `)` or with `Esc`; `Ctrl+Shift+Space` shows it on
  demand. Turn it off with **Show parameter hints** (*Editor* group).
- **Highlights.** With the cursor next to a bracket, it and its partner are highlighted (brackets inside strings
  and comments do not count). With the cursor on a name, every other use of that name is lightly highlighted.
- **Go to function.** `Ctrl+R` lists the functions of the file with their parameters and line; type a few letters
  and press `Enter` to jump there.
- **Moving lines.** `Alt+Up` / `Alt+Down` move the current line, or the selected lines, up or down;
  `Shift+Alt+Up` / `Shift+Alt+Down` copy them above or below. One `Ctrl+Z` undoes it.
- **Find and replace.** `Ctrl+F` finds (`Enter` next, `Shift+Enter` previous), `Ctrl+H` (on a Mac
  `Option+Cmd+F`) opens Replace as well. **Aa** matches the case, **W** matches whole words only, the counter says
  how many matches there are. **Replace** replaces the selected match and goes to the next one, **All** replaces
  every match at once: one `Ctrl+Z` undoes all of it.
- **Go to line.** `Ctrl+G`.
- **Status line.** Under the text: line and column, how many characters are selected, the language, the line
  endings (LF or CRLF, kept when saving), indentation and encoding.
- **Errors in the text.** After a build, lines the compiler complained about get a red (error) or orange (warning) wavy
  underline and a dot in the margin; hover for the message. Editing the text removes them until the next build.

Files over 3 MB open in VS Code instead.

## 5. Options

Every option is remembered. The **Command** box under the editor shows its effect at once: the compiler and
your files stand out, header folders found for you are in the accent colour, and **Copy** puts the exact
command (full paths) on the clipboard, ready to paste in a terminal. Hover over any row for what it does.

### Compiler

| Row | Flag | Meaning |
|---|---|---|
| **Language** | | C, C++ or D. Chosen for you from the file's extension. |
| **Standard** | `-std=...` | C89 to C23, C++98 to C++26. Standards your GCC is too old for are hidden. D has one, `d2`: its compiler's version decides. |
| **Optimisation** | `-O0` ... `-O3` | `-O0` (no optimisation, best for debugging), `-Og` (light, debug-friendly), `-O2` (fast), `-O3` (fastest, sometimes bigger). |
| **Warnings** | `-Wall -Wextra -Wpedantic` | Catches many bugs before they run. Keep it on. |
| **Debug information** | `-g` | Lets the debugger and the sanitizers show line numbers. |
| **Memory checks** | `-fsanitize=address,undefined` | See [section 9](#9-memory-checks). Linux and macOS. |
| **Stop on undefined behaviour** | `-fsanitize=undefined -fsanitize-undefined-trap-on-error` | Overflow and bad shifts stop the program. Works everywhere, Windows included; gives no report, only a stop. |

### Run

| Row | Shown for | Meaning |
|---|---|---|
| **F5 runs** | always | The run mode, see [section 6](#6-run-modes). One line under it says what the mode does; hover for more. |
| **Arguments** | modes that run the program | Passed to `main(argc, argv)`. |
| **Input** | Run here, Check, Benchmark, Compare | Sent to the program's standard input (`scanf`, `std::cin`), or written to the file it reads (see [USACO](#programs-that-read-and-write-files-usaco)). Paste a whole sample: its label counts the lines and values, and the box grows to show it. |
| **Expected output** | Check | What the program should print. |
| **Time limit** | Run here, Check, Test all | Stops the program after this many seconds. *None* means no limit. |
| **Number of runs** | Benchmark, Compare | How many times to run each build. |
| **Run again on every save** | always | Each save (here or in VS Code) presses F5 for you. |

### More options

Folded away under **More options** (click the caption to open it; the launcher remembers):

| Row | Flag | Meaning |
|---|---|---|
| **Treat warnings as errors** | `-Werror` | Forces a clean build. |
| **GNU extensions** | `-std=gnu17` instead of `-std=c17` | GCC's own additions to the language. |
| **Compile every file in the folder** | | All `.c` (or `.cpp`, or `.d`) files of the folder are compiled together: for programs split into several files. The modules a D file imports are always compiled with it. |
| **Static link** | `-static` | The executable runs on another computer without GCC (Windows and Linux). |
| **Explain errors in plain English** | | Adds `hint:` lines under errors and crashes. |
| **Extra flags** | | Anything else for GCC: `-DDEBUG`, `-lm`, `-march=native`... D has its own, written as DMD writes them with any compiler: `-version=LOCAL`, `-unittest` |
| **Suggest names while typing** | | The autocomplete list of [section 4](#4-the-editor). |
| **Parameter hints** | | The card above the cursor while you type a call ([section 4](#4-the-editor)). |

### Headers in another folder

Courses and projects often keep shared headers apart from the exercises:

```text
course/
  CMakeLists.txt
  common/kutil.hpp          <- #include "kutil.hpp"
  ex01_timing/exercise.cpp
```

CMake adds `-Icommon`; a single-file build would say *kutil.hpp: No such file or directory*. The launcher and
`cdk` read your `#include "..."` lines and, for a header that is not next to the file, look in the folders
around it: its parents up to the project root (a `CMakeLists.txt`, `.git`, `Makefile`...) and their
subfolders (`common/`, `include/`, `utils/`...). Each folder found becomes an `-I` flag, shown in the
**Command** box. When the same name exists in two places, the copy closest to your file wins. Add `-I`
yourself in **Extra flags** only for headers outside the project.

## 6. Run modes

**F5 runs** picks one of eleven modes. Every mode builds first if anything changed (a source file, an
included header, an option, the compiler), and keeps its own executable, so switching modes does not rebuild
every time.

| Mode | What it does | Executable |
|---|---|---|
| **Run here** | Runs in the Output panel with the Input box as stdin. Shows the time, the exit code and the **peak memory**. | `build/<name>` |
| **Run in a terminal** | Runs in its own terminal window, for programs that ask questions as they go. | `build/<name>` |
| **Make a standalone executable** | An optimised, stripped, statically linked executable in `dist/`, not run. **Show** opens its folder. | `dist/<name>` |
| **Make a standalone executable and run it** | The same, then runs it outside the DevKit's environment, the way someone double-clicking it would. | `dist/<name>` |
| **Test all samples** | Runs every sample next to the file and gives each a verdict. See [section 7](#7-testing-against-samples). | `build/<name>` |
| **Check against expected output** | Runs once and compares with the Expected output box (or `<name>.out`). | `build/<name>` |
| **Benchmark** | Runs 2 to 1000 times with the output hidden; fastest, median, mean and slowest time. Choose `-O2` first. | `build/<name>` |
| **Compare optimisation levels** | Builds at `-O0`, `-O2` and `-O3`, runs each *Number of runs* times, and prints one table. | `build/<name>-O0`, `-O2`, `-O3` |
| **Debug in a terminal** | Opens a `-O0 -g` build in GDB (LLDB on macOS). | `build/<name>-debug` |
| **Show assembly** | The file compiled to assembly, each source line above its instructions. Nothing runs. | `build/<name>.s` |
| **Vectorisation report** | Which loops GCC turned into SIMD instructions, and why not for the others. Nothing runs. | none |

**Compare optimisation levels**, in detail. It leaves *Memory checks* and *Stop on undefined behaviour* out of the
three builds, because they slow each level down by a different amount. The table reads:

```
level       median    fastest   speed-up       size
-O0         869 ms     853 ms       1.0x   145.1 KB
-O2         165 ms     162 ms       5.3x   165.7 KB
-O3         200 ms     190 ms       4.4x   165.5 KB
✓ Fastest: -O2, 5.3x the speed of -O0
```

*speed-up* is the median time at `-O0` divided by the median time at that level: 869 / 165 ≈ 5.3. When every
run takes under 5 ms, the times are mostly the cost of starting a program, and the launcher says so: give it a
bigger input.

## 7. Testing against samples

**Test all samples** works like an online judge (Codeforces, USACO, Prologin, France-IOI). It looks for samples
in these places, all at once:

| Layout | Example for `sum.cpp` | Shown as |
|---|---|---|
| One sample next to the file | `sum.in` + `sum.out` (or `sum.ans`) | `sample` |
| Numbered samples next to the file | `sum.2.in` + `sum.2.out`, `sum-3.in` + `sum-3.out`, `sum_4.in` + `sum_4.ans` | `2`, `3`, `4` |
| A samples folder next to the file | `tests/1.in` + `tests/1.out` (also `samples/`, `test/`, `sample/`, `data/`) | `tests/1` |
| A folder named after the program | `sum/1.in` + `sum/1.out` | `sum/1` |
| A shared folder for several programs | `tests/sum-1.in` + `tests/sum-1.out` | `tests/sum-1` |

The expected output may end in `.out`, `.ans`, `.a`, `.answer` or `.expected`. An expected file with no input
(`sum.out` alone) runs with an empty stdin. Numbers sort naturally: 2 comes before 10.

Each test gets one of four verdicts:

| Verdict | Means |
|---|---|
| **Accepted** | Same output. Spaces at line ends, blank lines and Windows line endings are ignored. Like USACO's and Codeforces' checkers, an answer with the same words in other spacing (`23 28` on one line, `23` and `28` on two) is accepted too, and the verdict says *ignoring spacing and blank lines*. |
| **Wrong answer** | The first difference is shown (`line 1 differs: expected '11', got '10'`), then the lines that differ, expected above got. |
| **Time limit exceeded** | Still running at the time limit (10 s per test if you set none). |
| **Runtime error** | The program crashed or returned something other than 0. Its last lines of output are shown. |

The summary says `✓ All 3 tests passed` or `error: 2 of 5 tests passed`, the slowest time, and **Stop** ends a
long run between two tests.

The **New file** templates *Competitive programming* and *USACO, file input/output* (each in C, C++ and D)
create `<name>.in` and `<name>.out` for you. `examples/cpp/08_max_subarray.cpp` comes with three samples to
try, and `examples/c/07_test_cases.c` with two.

### Pasting a sample

Copy the sample input from the problem's page and paste it in the **Input** box as it is. Several test cases,
blank lines between them, a missing newline at the end: all fine. What a web page or a PDF slips into copied
text is cleaned before the program reads it: non-breaking spaces become plain spaces, zero-width characters
and a BOM go, and `−5` (a typographic minus) becomes `-5`. Sample files get the same care: a `.in` saved by
Notepad with a BOM no longer breaks `cin >> n`.

### Programs that read and write files (USACO)

USACO asked until 2020 for programs that read `<problem>.in` and write `<problem>.out`, and many training pages
still do. The launcher and `cdk` recognise these lines:

```cpp
freopen("paint.in", "r", stdin);   freopen("paint.out", "w", stdout);
std::ifstream fin("paint.in");     std::ofstream fout("paint.out");
FILE *in = fopen("paint.in", "r"); // C
setIO("paint");                    // the USACO Guide's template
```

Such a program runs in `build/files/<name>/`, not next to its source:

| Run mode | What happens |
|---|---|
| **Run here** | The Input box is written to `paint.in` (empty box: `paint.in` next to the source is used). Once the program ends, `paint.out` is shown in the Output panel. |
| **Check** | The same, and `paint.out` is compared with the Expected output box (or `paint.out` next to the source). |
| **Test all samples** | Each sample is written to `paint.in` in turn, and `paint.out` is judged. |

Since the program writes its `paint.out` in `build/files/`, a `paint.out` next to the source (the expected
answer) is never overwritten. If there is no input at all, the program is not run: it would read nothing,
`t` would hold garbage and it would loop. Lines in comments or strings do not count, and neither do lines
inside `#ifdef LOCAL` unless *Extra flags* has `-DLOCAL`. Lines inside `#ifndef ONLINE_JUDGE` do count,
because only the judge defines that.

## 8. Time limit and memory

**Time limit** (in *Run*) stops a program that runs too long: an infinite loop, a `scanf` waiting for input that
never comes, an algorithm too slow for its input. The output then says
`error: time limit exceeded: stopped after 2 s` with a hint.

After a run, the last line shows the **peak memory**: the most memory the program used at any moment, the figure
judges compare with their memory limit.

```
✓ Finished in 0.012 s, exit code 0  ·  peak memory 3.4 MB
```

How it is measured:

- **Windows**: the process's *peak working set*, read from Windows after the program ends.
- **Linux and macOS**: the program is started through a tiny helper, `devkit-run`, compiled from
  `devkit/runner.c` with your GCC the first time it is needed (it lives in `~/.cdevkit/bin`). Measuring directly
  from the launcher would include the launcher's own memory, because on these systems a new program starts as a
  copy of the process that launched it. If the helper cannot be built, the run simply shows no memory figure.

A program that only uses a little memory still shows a few megabytes: that is the C or C++ runtime itself.

## 9. Memory checks

**Memory checks** builds with AddressSanitizer and UndefinedBehaviorSanitizer. The program runs about twice as
slowly, and the first memory error stops it with a report naming the line:

```
04_crash_demo.c:31:12: runtime error: store to null pointer of type 'volatile int'
    #0 0x5645c6b1e866 in main 04_crash_demo.c:31
hint: A null pointer is dereferenced: check the pointer before using it.
```

It finds:

| Problem | Typical cause |
|---|---|
| heap-buffer-overflow | `v[v.size()]`, a loop running to `<= n`, `malloc(n)` instead of `malloc(n * sizeof(int))` |
| stack-buffer-overflow | the same on a local array |
| use-after-free | a pointer used after `delete` / `free`; a reference into a vector that grew |
| double-free | `delete` twice on the same pointer |
| memory leaks (Linux) | `new` / `malloc` never freed |
| signed integer overflow | `int` too small for a sum or a product: use `long long` |
| bad shifts, division by zero, null pointers | as named |

Double-click the `file:line` of the report to jump there. A *hint* line under the report says what it means in
plain words.

Memory checks are not available on Windows: MinGW GCC ships no sanitizer runtime. There, use **Stop on undefined
behaviour**, and *Debug in a terminal* to find the line.

## 10. Reading errors

Under the compiler's own messages, a `hint:` line says what each problem means and the usual fix (about 40 common messages:
missing `;`, `cout` without `std::`, a header not found, `undefined reference`, curly quotes pasted from the
web...). A crash gets its likely cause (segmentation fault, stack overflow, division by zero, abort). Sanitizer
reports and time-outs get their own hints. Double-click any `file:line` in the output to go there. Turn hints off
with **Explain errors in plain English**.

## 11. Appearance

The ◐ button (in both apps) chooses:

- **Automatic** (follows the system, and switches live), **Light** or **Dark**;
- one of 8 **accent colours**: blue, purple, pink, red, orange, yellow, green, graphite;
- the **font**: Apple's **SF Pro** when it is installed (always on a Mac), otherwise **Inter**, the free font
  closest to it, which ships with the app. *System font* uses Segoe UI, Cantarell or Ubuntu instead.

`Ctrl+=` and `Ctrl+-` make the output text bigger or smaller, `Ctrl+0` resets it.

## 12. Keyboard shortcuts

On a Mac, `Ctrl` is `Cmd`.

| Shortcut | Action |
|---|---|
| `F5` | Do what the run mode says (saves and builds first) |
| `Shift+F5` | Stop |
| `Ctrl+B` | Build only |
| `Ctrl+K` / `Ctrl+P` | Search files and actions |
| `Ctrl+N` | New file from a template |
| `Ctrl+O` / `Ctrl+Shift+O` | Open a file / a folder |
| `Ctrl+S` | Save |
| `Ctrl+F` | Find |
| `Ctrl+H` (Mac: `Option+Cmd+F`) | Find and replace |
| `Ctrl+G` | Go to line |
| `Ctrl+Space` | Show suggestions |
| `Ctrl+Shift+Space` | Show parameter hints |
| `Ctrl+R` | Go to a function of the file |
| `Alt+Up` / `Alt+Down` | Move lines (with `Shift`: copy them) |
| `Ctrl+/` | Comment or uncomment lines |
| `Tab` / `Shift+Tab` | Indent / unindent the selection |
| `Ctrl+=` / `Ctrl+-` / `Ctrl+0` | Output text size |

## 13. Where things are stored

| What | Where |
|---|---|
| Launcher settings (options, recent files, run mode, time limit) | `~/.cdevkit/launcher.json` |
| Appearance, accent, font (both apps) | `~/.cdevkit/appearance.json` |
| Drawn theme images (switches, chevrons) | `~/.cdevkit/theme/` |
| The memory helper | `~/.cdevkit/bin/devkit-run-<hash>` |
| Crash report, if an app ever crashes | `~/.cdevkit/crash.log` |
| The file `cdk` ran last in each folder | `~/.cdevkit/cli.json` |
| The `cdk` command on Windows (after `install-cli`) | `~/.cdevkit/bin/cdk.cmd` |
| Executables | `build/` next to your file; standalone ones in `dist/` |
| Rebuild records | `build/<name>.stamp.json` |

`~` is your home folder (`C:\Users\<you>` on Windows). Deleting `~/.cdevkit` resets both apps.

## 14. Troubleshooting

| Symptom | Fix |
|---|---|
| F5 does nothing | Something is still running (look at the activity view). Wait, or press Stop. |
| The pill says *GCC not found* | Install the **Classic pack** in the setup app, then restart the launcher. |
| The pill says *D compiler not found* | Install the **D language** pack, then restart the launcher. C and C++ work without it. |
| D: *module has non-identifier characters in filename* | The name of the file (`01_hello.d`) cannot be a module name: put `module hello;` on its first line. |
| D: errors in correct code on Ubuntu 22.04 | Its GDC 11 speaks the D of 2018. Install GDC 12 or later, LDC or DMD. |
| No *peak memory* on Linux or macOS | The helper could not be built: check that GCC works (*Verify* in the setup app). |
| *Memory checks* is greyed out | You are on Windows: MinGW has no sanitizers. Use *Stop on undefined behaviour*. |
| Memory checks: `cannot find -lasan` | Your GCC lacks the sanitizer libraries. Linux: install `libasan` (Fedora: `libasan libubsan`). |
| *Test all* says *no samples found* | Name them as in [section 7](#7-testing-against-samples); **Show other files** shows them in the explorer. |
| Every test is *Time limit exceeded* | The program waits for input it never gets (wrong file name?), or is too slow: set a bigger limit or use `-O2`. |
| The program prints nothing with the sample in the Input box | It may read a file: is the name in `freopen` written as a plain string? Names built at run time (`sprintf`) are not detected. Write the input to that file yourself. |
| *Wrong answer* with output that looks right | Look at the lines it lists: often a missing line, `long long` overflow, or a trailing `.0`. Spacing alone is never the reason. |
| Suggestions get in the way | Switch off **Suggest names while typing**; `Ctrl+Space` still works. |
| No parameter hint for a function | It is not in the library table and not defined in this file (a function from another file or a header): only those two sources are read. |
| `Alt+Up` does nothing on Linux | Some desktops take `Alt+arrow` for themselves; change that desktop shortcut. |

More in the README's *Common problems*.

## 15. The cdk command line

`cdk` does what the launcher does, in a terminal: no window, so it also works over SSH. It builds the same
way as the launcher (same options, same `build/` folder, same rebuild check), so switching between the two
never rebuilds for nothing.

### Putting it on your PATH

Once, from the DevKit folder:

| System | Command | What it changes |
|---|---|---|
| Windows | `cdk.cmd install-cli` | writes `~/.cdevkit/bin/cdk.cmd` and adds that folder at the end of your **user** PATH |
| macOS, Linux | `./cdk install-cli` | links `~/.local/bin/cdk` and, if that folder is not on PATH yet, adds one marked line to `~/.zshrc`, `~/.bashrc` / `~/.bash_profile`, a fish `conf.d` file, or `~/.profile` |

Open a **new** terminal afterwards (open ones keep the old PATH), then check with `cdk doctor`.
`cdk uninstall-cli` undoes both changes; `--dry-run` shows what either would change. No administrator rights
are needed. The first `cdk` sets up Python like the start files do, if the apps were never opened.

### Tab completion

`cdk completion SHELL` prints a script that makes Tab complete the commands and your C, C++ and D files
(folders too; other files are left out). It writes nothing itself: add one line to your shell's start-up
file, then open a new terminal.

| Shell | Line to add | File |
|---|---|---|
| PowerShell | `cdk completion powershell \| Out-String \| Invoke-Expression` | `$PROFILE` (`notepad $PROFILE`) |
| bash | `eval "$(cdk completion bash)"` | `~/.bashrc` |
| zsh | `eval "$(cdk completion zsh)"` | `~/.zshrc`, after `compinit` |

The first word completes to a command or a file (`cdk b` + Tab offers `build`, `bench` and `bfs_v2.cpp`);
after a command, to files. In PowerShell, `Ctrl+Space` shows the list with each command's description.

### Choosing the file without typing its name

| You type | cdk runs |
|---|---|
| `cdk` | the file you ran last in this folder; else the only file with a `main()`; else a numbered list |
| `cdk main.cpp`, `cdk usaco/bfs.cpp` | that file |
| `cdk bv` | the file whose name best matches: the letters must appear **in order**, and letters at the start of a word count most, so `bv` finds `bfs_v2.cpp` |
| `cdk usaco` | a folder: as `cdk` inside it |

When two files match equally well (`cdk ma` with `main.cpp` and `math.cpp`), cdk shows a numbered list: type
a number, press Enter for the first, or type more letters to narrow it. In a script (no terminal to ask in)
it stops with exit code 2 and lists the files instead. `cdk list` shows every file it can run here.

The first word is a file unless it is a command, so `cdk bv` means `cdk run bv`. Everything after `--` goes to
your program: `cdk run sol -- 5 7`.

### Commands

| Command | Short | What it does |
|---|---|---|
| `run [file]` | `r` | build if something changed, then run in this terminal; the keyboard is the program's input |
| `build [file]` | `b` | compile now, into `build/` |
| `cmd [file]` | | print the compiler command without building (`--for exe`, `debug`, `asm`, `vec`: another build's command) |
| `test [file]` | `t` | every sample (`name.in` / `name.out`, `tests/1.in`...), each with a judge's verdict |
| `watch [file]` | `w` | rebuild and run on every save (`-T`: test instead); a new save stops the old run |
| `bench [file]` | | time several runs (`-n`), output hidden |
| `compare [file]` | | time the program at -O0, -O2 and -O3 |
| `asm [file]` | `a` | the assembly, each source line above its instructions (on stdout: `cdk asm x | less`) |
| `vec [file]` | | which loops GCC vectorised, and why not the others |
| `debug [file]` | `d` | a -O0 -g copy opened in GDB (LLDB on macOS), in this terminal |
| `exe [file]` | | a standalone executable in `dist/` |
| `new NAME` | `n` | a file from a template (`--list` shows them, `-t cpp_contest` picks one) |
| `list [folder]` | `ls` | the files with a `main()` |
| `doctor` | | GCC, the D compiler, debugger, CMake, memory checks, whether `cdk` is on PATH |
| `completion SHELL` | | a Tab completion script for `bash`, `zsh` or `powershell` (see [Tab completion](#tab-completion)) |

### Options

The defaults are the launcher's settings (`~/.cdevkit/launcher.json`); options override them for one command.

| Option | Meaning |
|---|---|
| `-s 17`, `-s c++23`, `-s gnu++17`, `-s c11` | standard |
| `-O2` (also `-O0`, `-Og`, `-O3`) | optimisation |
| `--san` / `--no-san` | memory checks (Linux and macOS) |
| `--whole` | compile every source file of the folder |
| `--flags "-DLOCAL"` | extra compiler flags |
| `--rebuild` | build even if nothing changed |
| `-i FILE` | send FILE to the program's input, or write it to the file a USACO program reads (`run`, `watch`, `bench`, `compare`) |
| `-p`, `--paste` | the clipboard as the input: copy the sample from the problem's page, then `cdk -p` (Linux needs `wl-paste`, `xclip` or `xsel`) |
| `-t SEC` | time limit (`run`, `watch`, `test`; tests default to 10 s) |
| `-q` | `run` only: just the program's output and errors |
| `-v` | show the compiler command |

### Output and exit codes

cdk's own messages go to **stderr** and your program's output to **stdout**, so `cdk run sol > out.txt`
captures the program alone. Colours are used in a terminal only; set `NO_COLOR=1` to turn them off.

| Exit code | Meaning |
|---|---|
| your program's code | `run`: what the program returned; a crash by signal N gives 128 + N |
| 0 / 1 | `test`: all passed / not all; other commands: done / failed (build error...) |
| 2 | cdk could not do what you asked: unknown file or option, several files matched in a script |
| 124 | time limit exceeded |
| 130 | stopped with Ctrl+C |
