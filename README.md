<p align="center">
  <picture>
    <source media="(prefers-color-scheme: light)" srcset="docs/banner-light.png">
    <img src="docs/banner.png" alt="DevKit for C, C++ and D" width="100%">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/yassinox-uz/cdevkit/releases/latest"><img alt="latest release" src="https://img.shields.io/github/v/release/yassinox-uz/cdevkit?color=0aa5a5"></a>
  <a href="https://github.com/yassinox-uz/cdevkit/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/yassinox-uz/cdevkit/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Windows, macOS, Linux" src="https://img.shields.io/badge/Windows%20%7C%20macOS%20%7C%20Linux-supported-0b6e8a">
  <img alt="licence MIT" src="https://img.shields.io/badge/licence-MIT-lightgrey">
</p>

**C/C++ DevKit** sets up everything you need to write **C, C++ and D** on **Windows, macOS and Linux**: GCC for C and C++, and, if you want it, a D compiler (DMD, LDC or GDC). Its launcher and the `cdk` command then build, run and test any `.c`, `.cpp` or `.d` file.

<p align="center">
  <img src="docs/launcher.png" alt="Launcher running a D program, dark appearance" width="49%">
  <img src="docs/launcher-light.png" alt="Launcher running a C++ program, light appearance" width="49%">
</p>
<p align="center">
  <img src="docs/setup.png" alt="Setup app" width="49%">
  <img src="docs/palette.png" alt="Ctrl+K: search files and actions" width="40%">
</p>

**Documentation:** [User guide](docs/USER_GUIDE.md) (every feature, option and shortcut) ·
[How it works](docs/ARCHITECTURE.md) (for contributors) · [Changelog](CHANGELOG.md)

## New in 1.9.0: D, next to C and C++

- **D files work like C and C++ files** in the launcher, the mini card and `cdk`: build, run, samples and verdicts,
  assembly, comparison, hints, colours, autocomplete, parameter hints, templates. `cdk new sol.d` starts one.
- The new **D language** pack installs the compiler: DMD on Windows, LDC on macOS, GDC on Linux. Any of the
  three is used if you already have one. C and C++ do not need it.
- **96 test programs** in C, C++ and D under [tests/programs](tests/programs/README.md), 20 of them the same
  problem solved in all three languages: a good place to compare them.

## New in 1.8.0: input the way contest problems give it

- **USACO file input and output.** A program that reads `paint.in` and writes `paint.out` (`freopen`,
  `ifstream`, the USACO Guide's `setIO("paint")`) now gets the Input box written to `paint.in`, and its
  `paint.out` appears in the Output panel. *Check* and *Test all samples* judge it too. Before, it printed
  nothing and often hung.
- **Paste a sample straight from the problem's page.** Non-breaking spaces, a BOM, `−5` and missing final
  newlines are cleaned, blank lines between test cases are fine, and the box shows *11 lines, 21 values*.
  In a terminal: `cdk -p` runs with the clipboard as input.
- **Fairer verdicts.** Answers that differ only in spacing are accepted, as USACO and Codeforces accept them,
  and a *Wrong answer* lists the lines that differ.
- **New templates** for several test cases in C, and USACO file I/O in C and C++. Also the **mini card**:
  a small window beside VS Code (`Ctrl+Shift+M`).

## New in 1.7.0: tab completion for `cdk`

`cdk completion powershell`, `bash` or `zsh` prints a script that completes the commands (with their
descriptions in PowerShell) and your C and C++ files when you press Tab. Load it once from your shell's
start-up file:

```text
cdk completion powershell | Out-String | Invoke-Expression    # in $PROFILE (PowerShell)
eval "$(cdk completion bash)"                                  # in ~/.bashrc
eval "$(cdk completion zsh)"                                   # in ~/.zshrc, after compinit
```

Also fixed: on Windows, the first start failed with *Could not install the Qt interface* when the newest
Python installed was too new for the app's Qt (Python 3.15).

## New in 1.6.0: the `cdk` command line

Build, run and judge your files from any terminal, on Windows, macOS and Linux, without typing whole file names:

```text
cdk                      run the file you ran last in this folder (or choose one from a list)
cdk bv                   run the file whose name best matches "bv": bfs_v2.cpp
cdk r -O2 -s 17 sol      run sol.cpp built with -O2 -std=c++17
cdk run main.cpp -- 5 7  everything after -- goes to your program
cdk test                 judge every sample: Accepted, Wrong answer, Time limit exceeded, Runtime error
cdk watch -T             test again every time you save
cdk cmd sol              print the exact GCC command for sol.cpp
```

Also in 1.6.0: headers kept in a folder next to your exercises (`common/kutil.hpp`, `include/...`) are found
and added with `-I` for you, in the launcher and in `cdk`. The launcher's options column is shorter: one line
per option, explanations on hover, and the settings you set once folded under **More options**. The
**Command** box has colours and a **Copy** button.

Put it on your PATH once with `./cdk install-cli` (macOS, Linux) or `cdk.cmd install-cli` (Windows), then
open a new terminal. Every command is in the [user guide](docs/USER_GUIDE.md#15-the-cdk-command-line).

## New in 1.5.0 "Aqua"

- **Test all samples**: one key runs every sample next to your file (`name.in` / `name.out`, `name.2.in`...,
  or a `tests/` folder with `1.in` / `1.out`, as USACO gives them) and gives each a judge's verdict: *Accepted*,
  *Wrong answer* (with the first line that differs), *Time limit exceeded* or *Runtime error*, with its time and
  memory.
- **Time limit and peak memory**: set a limit in seconds, and every run ends with the most memory it used, the
  two numbers contest judges check.
- **Memory checks** (Linux and macOS): AddressSanitizer and UBSan find out-of-bounds accesses, use after free,
  leaks and overflows, stop at the guilty line, and a hint explains the report in plain English.
- **Compare optimisation levels**: `-O0`, `-O2` and `-O3` built, timed and sized in one table.
- **Find and replace** (`Ctrl+H`, with match case and whole words) and **autocomplete** (your own names first,
  then the language and the standard library; `Tab` accepts, `Ctrl+Space` asks).
- **A System Settings look**: options in rounded grouped lists with the switch on the right, Xcode's activity
  view in the toolbar, a status line under the editor, and notices such as *Build Succeeded* that fade in and out.
- **Faster**: the window no longer wakes the processor 30 times a second while idle, and typing compiler flags
  in a big folder is six times faster.
- **Parameter hints, as in VS Code**: type `printf(`, `std::sort(` or a call to one of your own functions and a
  card above the cursor shows its parameters, the one you are typing highlighted, with a line saying what it does.
  About 80 C and C++ library functions are described, and your own functions are read from the file as you type.
- **An editor that helps like VS Code's**: matching brackets and every use of the name under the cursor are
  highlighted, `Ctrl+R` lists the file's functions to jump to, and `Alt+Up` / `Alt+Down` move lines
  (`Shift+Alt` copies them).
- **A Mac-style interface**: Apple's system colours, rounded cards, segmented controls and switches like
  System Settings, line icons in the spirit of SF Symbols, and a title bar that matches on Windows 10 and 11.
- **Light, dark or automatic**, with **8 accent colours** (blue, purple, pink, red, orange, yellow, green,
  graphite): click the ◐ button in either app. The choice is shared by the setup app and the launcher.
- **Apple's font**: the interface uses **SF Pro** when it is installed (always on a Mac), and otherwise
  **Inter**, the free font closest to it, which now ships with the app (SIL Open Font License).
- **Ctrl+K: search everything**. One box finds any file of the open folder, a recent file, a run mode,
  a C or C++ standard, an option or a theme, like Spotlight.
- **Ctrl+N: New file from a template**: C or C++ program, competitive programming (fast I/O, with a
  `.in` and a `.out` so *Check* mode works at once), a class, tests with `assert`, arrays and functions.
- **Errors explained in plain English**. Under GCC's own messages, a *hint* line says what each problem
  means and the usual fix (missing `;`, `cout` without `std::`, a header not found, `undefined reference`,
  signed/unsigned comparisons, curly quotes pasted from the web...), and a crash gets its likely cause.
  It can be turned off under *More options*.
- **Bigger or smaller output text** with `Ctrl+=` and `Ctrl+-` (`Ctrl+0` resets), remembered.
- **A code editor inside the launcher.** The file you choose opens above the output, with C and C++
  colours in the style of Xcode, line numbers, auto-indent, brackets that close themselves, `Tab` and
  `Shift+Tab` on a block, `Ctrl+/` to comment lines, `Ctrl+F` to find and `Ctrl+G` to go to a line.
  **F5 saves for you** before it builds. VS Code is still one click away (*VS Code* opens it at your line).
- **Errors in the code, not only in the log.** After a build, the lines GCC complained about get a red
  (error) or orange (warning) wavy underline and a dot in the margin; hover for the message. A failed
  build scrolls straight to the first error, and double-clicking any error in the output jumps there.
- **The editor follows the disk.** Save in VS Code and the launcher shows the new text at once (it never
  replaces unsaved work: it asks before leaving a file you changed).
- **Run again on every save**: tick it, then each `Ctrl+S` (here or in VS Code) rebuilds and reruns.
- **Show assembly**, a new run mode: your file compiled to assembly, cleaned of GCC's bookkeeping, with each
  source line written above its instructions and C++ names made readable. Try it at `-O0`, then at `-O2`.
- **Vectorisation report**, a new run mode: for every loop, whether GCC turned it into SIMD instructions
  (4 or 8 numbers at a time) and, if not, why, in plain words.

Full details in [CHANGELOG.md](CHANGELOG.md).

## Start

For the version number, rely on the [latest GitHub release](https://github.com/yassinox-uz/cdevkit/releases/latest). It is the reference; the badge above reads from it, and the files in this folder may be ahead of the last release. This README describes version **1.9.0**, and every version is listed in [CHANGELOG.md](CHANGELOG.md).

You'll need:

| | Windows | macOS | Linux |
|---|---|---|---|
| System | Windows 10 or 11 | a recent macOS | a desktop distribution using apt, dnf or pacman |
| Package installer | **winget** (the "App Installer" from the Microsoft Store, already there on most PCs) | Homebrew, which the app installs for you | already included |
| Rights | one UAC prompt per install | your password, once, for Homebrew | your password, once |
| Python | none: a private copy is downloaded if needed | none | none |

On every system you also need an internet connection (for the first start and for the installs) and room on the disk for the toolchain you choose. Python 3.10 or newer is only used if it is already installed; otherwise the app brings its own. Only if you run the code from source (see [Working on the code](#working-on-the-code)) do you need Python yourself, plus **PySide6-Essentials 6.8 to below 6.12**, which the start files install for you.

> **Prefer the terminal?** Every step is also written out as commands:
> [Windows](docs/install/WINDOWS.md) · [macOS](docs/install/MACOS.md) · [Linux](docs/install/LINUX.md)

**You do not need Python.** Unzip the folder and start the app:

| System | Open the setup app | Open the launcher |
|---|---|---|
| **Windows 10/11** | double-click `setup.bat` | `launcher.bat` |
| **macOS** | double-click `setup.command` | `launcher.command` |
| **Linux** | `./setup.sh` | `./launcher.sh` |

The first start takes a minute or two:

1. It looks for Python 3.10 or newer, preferring 3.13 down to 3.10 (a newer Python may not have the Qt version the app uses yet: then it uses the private copy below). If there is none, it downloads a private copy (about 60 MB, once) into a `.runtime` folder inside the kit, using [uv](https://github.com/astral-sh/uv). uv is pinned to one version and checked against its SHA-256 before it runs.
2. It installs the Qt interface, PySide6, into a `.venv` folder inside the kit (75 MB on Windows, about 110 MB on macOS, once).

Nothing is installed on your system: delete the folder and everything is gone. To always use the private Python, set the environment variable `CDEVKIT_PORTABLE=1`.

**Updating:** replace the files (or `git pull`) and start the app as usual. When `requirements.txt` has changed, the environment is rebuilt automatically on the next start.

There is deliberately **no .exe**. An unsigned .exe makes Windows SmartScreen show an "unrecognised app" warning, and avoiding that needs a paid code-signing certificate. Windows may still ask for confirmation once, because the zip came from the internet: to skip that, right-click the zip, choose **Properties**, tick **Unblock**, then extract. Cloning with `git clone` avoids it entirely. On macOS, if a `.command` file is blocked, right-click it and choose **Open**.

Then click **Install pack** on the Classic pack, go to **Verify** and click **Compile test programs**.

## Examples to test with

The `examples/` folder has 23 small C, C++ and D programs: hello world, input, pointers, classes, C++20 and C++23 features, D's ranges, a crash demo, contest problems with their samples, and five programs that draw images (gradient, Sierpinski triangle, Mandelbrot set, shapes, plasma). See [examples/README.md](examples/README.md).

## How each system gets GCC

| | Windows | macOS | Linux |
|---|---|---|---|
| Installs programs with | winget | Homebrew | apt, dnf or pacman |
| GCC comes from | MSYS2 (UCRT64) | Homebrew (`gcc-15`, `g++-15`) | your distribution |
| D compiler (optional) | DMD | LDC | GDC |
| Debugger | GDB | LLDB (Xcode tools), CodeLLDB in VS Code | GDB |
| PATH set up by the app | user PATH in the registry | `~/.zprofile` | nothing needed |
| Administrator rights | Windows prompt (UAC) | your password, in Terminal, once for Homebrew | one password dialog for all packages |

On macOS, plain `gcc` and `g++` are Apple Clang in disguise. The app always uses Homebrew's real GCC (`g++-15`) and warns you if only Clang is found.

## The packs

| Pack | Contents |
|---|---|
| **Classic** (recommended) | GCC, GDB, CMake + Ninja, Make, Git, VS Code, C/C++ and CMake Tools extensions. Plus MSYS2 on Windows; Xcode Command Line Tools, Homebrew and CodeLLDB on macOS |
| **D language** | The D compiler (DMD, LDC or GDC), DUB, code-d extension |
| **Code quality** | clang-format, clang-tidy, clangd, Cppcheck, Catch2, GoogleTest, clangd and Error Lens extensions |
| **GitHub in VS Code** | Pull Requests, Actions and GitLens extensions |
| **Extras** | **GitHub CLI**, ccache, Doxygen, Google Benchmark, Doxygen comment generator, Hex Editor |

After installing, the app configures things: the toolchain goes on PATH, and VS Code's user settings get the compiler path (a dated backup such as `settings.json.20261122-204500.bak` is written first, the last five are kept, and your own values are kept). Editor habits such as format-on-save are not set globally: new projects get them in their own `.vscode/settings.json`.

## The setup app

| Page | What it does |
|---|---|
| **Packs** | Install a whole pack or single items. Installed items show a green dot and are skipped. |
| **Configure** | PATH, VS Code settings, Git identity, GitHub sign-in (`gh auth login`), and a **New project** generator: a CMake project for C or C++, a DUB project for D, with build (`Ctrl+Shift+B`) and debug (`F5`) already set up. |
| **Verify** | Shows the version of every tool, then compiles and runs a C, a C++ and (if its compiler is installed) a D test program. On Windows it also warns when another MinGW comes before MSYS2's GCC on PATH. |

A **Cancel** button under the pages stops whatever is running, and any command that hangs is stopped after an hour.

## The launcher

Open a project folder or a single `.c`, `.cpp` or `.d` file, pick the language and the standard (C89 to C23, C++98 to C++26; D has one), choose warnings and optimisation, then press **F5**. The file opens in the built-in editor, and **F5** saves it before building. The exact compiler command is shown above the output. Lines with errors and warnings are underlined in the editor, and double-clicking an error in the output jumps to it (to VS Code for a file the editor cannot show). Standards your GCC is too old for are hidden. Crashes are explained in words (access violation, stack overflow, missing DLL...).

**Open folder...** shows the folder in an explorer on the left, like VS Code's: C, C++, D and header files each have their own icon, and a **green dot** marks every file that defines `main()`, the ones **F5** can build and run. Click a file to make it the current one, double-click it to open it in VS Code, right-click for Run, **Run as** (any of the run modes below), Build and Show in file manager. Opening a folder picks its first runnable file, so **F5** works straight away. `build/`, hidden folders and empty folders are left out; tick **Show other files** to see everything else. The tree follows the disk: new, renamed and deleted files show up by themselves, and a `main()` you add in VS Code gets its dot when you come back to the launcher. The folder is remembered, and `launcher_app.py <folder>` opens one directly.

**Mini card.** The card button in the toolbar (or `Ctrl+Shift+M`) swaps the window for a small one to keep beside VS Code: the file, **Build**, **Run**, **Stop**, the standard, the run mode, the input box and the output. It stays on top of other windows (the pin turns that off). Choose a file from its menu, which lists the other C, C++ and D files of the folder, or drop one on it. Turn on **Run again on every save** and each save in VS Code runs the program. The launcher remembers that you left it as a card, and `launcher.bat --mini` (or `./launcher.sh --mini`) opens it that way.

| Shortcut | Action |
|---|---|
| `Ctrl+Shift+M` | Mini card, and back to the full window |
| `Ctrl+K` (or `Ctrl+P`) | Search files, recent files, run modes, standards, options and themes |
| `Ctrl+N` | New file from a template, in the open folder |
| `Ctrl+O` | Open a file |
| `Ctrl+Shift+O` | Open a folder |
| `Ctrl+B` | Build only |
| `F5` | Do what the run mode says (rebuilds first if a source, an included header, an option or the compiler changed) |
| `Shift+F5` | Stop the running program or the build |
| `Ctrl+=` / `Ctrl+-` / `Ctrl+0` | Bigger, smaller, normal output text |
| `Ctrl+S` | Save the file in the editor (and run again, if *Run again on every save* is on) |
| `Ctrl+F` / `Ctrl+G` | Find in the file / go to a line |
| `Ctrl+H` (Mac: `Option+Cmd+F`) | Find and replace (match case, whole words, replace all) |
| `Ctrl+Space` | Suggestions for the name being typed (they also appear by themselves after three letters) |
| `Ctrl+Shift+Space` | Parameter hints for the call around the cursor (they also appear by themselves after `(`) |
| `Ctrl+R` | Go to a function of the file |
| `Alt+Up` / `Alt+Down` | Move the line or the selected lines (with `Shift`: copy them) |
| `Ctrl+/` | Comment or uncomment the selected lines |
| `Tab` / `Shift+Tab` | Indent / unindent the selected lines (4 spaces) |

The executable goes into a `build/` folder next to your source file, with a small `<name>.stamp.json` that records the command, the compiler version and the headers your code includes. That is how **F5** knows when to rebuild: changing `-O0` to `-O2`, a header in an `-Iinclude` folder or the compiler all trigger a new build, not only editing the source file. The modules a D file imports are found, compiled with it and watched too.

### Run modes

**F5 runs** in the *Run* section picks one of eleven modes. The big button at the top takes the mode's name (*Run*, *Make exe*, *Check*...), and the right-click menu of the explorer has them all under **Run as**.

| Mode | What it does | Output goes to |
|---|---|---|
| **Run here** | Builds if needed, runs in the Output panel. The **Input** box is sent to stdin. | `build/<name>` |
| **Run in a terminal** | Runs in its own terminal window: for programs that ask for input as they go (`scanf`, `std::cin`). | `build/<name>` |
| **Make a standalone executable** | Builds an optimised (`-O2`), stripped (`-s`), statically linked executable and does not run it. It works on another computer with the same system, without GCC. **Show executable** opens its folder. | `dist/<name>` (`.exe` on Windows) |
| **Make a standalone executable and run it** | The same, then starts it in a terminal with your normal environment, without GCC's folders on PATH, the way someone double-clicking it would. If it runs there, it really is standalone. | `dist/<name>` |
| **Test all samples** | Runs every sample next to the file (`<name>.in` + `<name>.out`, `<name>.2.in` + `<name>.2.out`..., a `tests/` or `samples/` folder of `1.in` + `1.out`...) and gives each a verdict: *Accepted*, *Wrong answer*, *Time limit exceeded*, *Runtime error*, with its time and memory. See the [user guide](docs/USER_GUIDE.md#7-testing-against-samples) for every layout. | `build/<name>` |
| **Check against expected output** | Runs with the **Input** box (or `<name>.in` next to the file) and compares what it prints with the **Expected output** box (or `<name>.out` / `<name>.ans`), like an online judge. Says *Accepted*, or the first line that differs. Spaces at line ends and blank lines at the end are ignored, nothing else. | `build/<name>` |
| **Benchmark** | Runs the program 2 to 1000 times with its output hidden, then shows the fastest, median, mean and slowest run. Choose `-O2` first: it warns if you measure a `-O0` build. | `build/<name>` |
| **Compare optimisation levels** | Builds at `-O0`, `-O2` and `-O3`, runs each several times with the Input box, and prints median and fastest time, speed-up and size. | `build/<name>-O0`, `-O2`, `-O3` |
| **Debug in a terminal** | Builds a `-O0 -g` copy and opens it in GDB (LLDB on macOS) in a terminal. GDB comes with the Classic pack. | `build/<name>-debug` |
| **Show assembly** | Compiles the file to assembly (Intel syntax on x86) with your options, and shows it cleaned: no directives, the source line above its instructions, C++ names demangled. Nothing runs. Compare `-O0` and `-O2`. | `build/<name>.s` |
| **Vectorisation report** | Compiles with `-O3` (or `-Ofast` if chosen) and GCC's `-fopt-info-vec` report, then lists each loop: vectorised (with the vector width) or not, with the reason in plain words. Nothing runs. | nothing kept |

**Time limit** (in *Run*) stops a program after that many seconds (*Run here*, *Check*, *Test all*). After each
run the output shows its **peak memory**; on Linux and macOS it is measured by a tiny helper compiled from
`devkit/runner.c` the first time, because measuring from the launcher would count the launcher's own memory.

Every mode keeps its own executable and its own rebuild record, so switching between *Run here* and *Make a standalone executable* does not rebuild each time. `dist/` is left out of the explorer, like `build/`.

About the standalone executable:

- **Windows**: fully static, so it needs none of MSYS2's DLLs. It is not signed, so SmartScreen may show the "unrecognised app" warning on other PCs (*More info* → *Run anyway*).
- **Linux**: fully static, so it runs on another Linux of the same architecture.
- **macOS**: Apple does not allow fully static programs. The GCC runtime (`libgcc`, `libstdc++`) is linked in, and the system libraries come from macOS itself, so it runs on other Macs with the same processor type.

### What differs for D

| | |
|---|---|
| Compiler | GDC if it is there, then LDC, then DMD |
| **Vectorisation report** | GDC only: the report is GCC's |
| **Debug in a terminal** | Not on Windows: DMD writes Microsoft's debug format, which GDB cannot read. Use VS Code (`cppvsdbg`) |
| **Memory checks** | LDC only. D checks array bounds itself, at every optimisation level |
| **Compare optimisation levels** | With DMD, `-O0` and `-O2` only: it has no levels between |
| **Show assembly** | With DMD, without the source lines |
| **Standalone executable** | D's library is inside. On Windows it may need `vcruntime140.dll`; on Linux, a C library at least as recent |
| **Extra flags** | Kept apart from C and C++'s. Written DMD's way (`-version=LOCAL`, `-unittest`), translated for GDC and LDC |
| File names | A D module's name must be a word: `01_hello.d` needs a `module hello;` line. New files get one |

A program that prints a lot does not slow the window down: if output arrives faster than it can be shown, the oldest waiting part is skipped and the log says so.

## Common problems

| Symptom | Fix |
|---|---|
| `gcc` not found in a terminal | Open a new terminal: PATH changes only reach new windows. |
| VS Code shows red squiggles on `#include` | Restart VS Code, or click **Configure VS Code for GCC**. |
| Windows: crash `0xC0000135` | A DLL is missing: add GCC to PATH, or switch on **Static link**. |
| Windows: crash `0xC0000139` | Another MinGW (from an old Code::Blocks, Strawberry Perl...) is earlier on PATH. The app puts MSYS2 first on your user PATH, but the system PATH always comes first: **Verify** names the culprit. Remove it or link statically. |
| macOS: Homebrew step "did not finish" | Complete the install in the Terminal window that opened, then click **Refresh status**. |
| Linux: "The Qt interface is installed but cannot start" | A minimal Linux (server, WSL, container) lacks the libraries Qt draws with. The message prints the install command for your distribution. |
| Linux: no password dialog appears | Your desktop has no `pkexec`; the app opens a terminal with `sudo` instead. |
| MSYS2 is not in `C:\msys64` | Set the environment variable `CDEVKIT_MSYS_ROOT` to its folder. |

**Memory checks** (AddressSanitizer + UBSan) work on Linux and macOS. MinGW GCC on Windows has no sanitizer runtime, so the switch is greyed out there: use **Stop on undefined behaviour**, which uses UBSan in trap mode and works on every system. On Linux, if a build with Memory checks says `cannot find -lasan`, install your distribution's `libasan` package.

## Working on the code

Run from source with your own Python 3.10+:

```
python -m venv .venv
.venv/bin/pip install -r requirements.txt        # Windows: .venv\Scripts\pip
.venv/bin/python setup_app.py                    # or launcher_app.py
```

Run the tests (315 of them, including GUI tests drawn off screen, so no window opens):

```
QT_QPA_PLATFORM=offscreen python -m unittest discover tests     # PowerShell: $env:QT_QPA_PLATFORM="offscreen"
```

The GUI tests also measure how long the window stops responding while output floods in and while a 2 400-file folder is scanned, so a freeze shows up as a failing test. CI runs everything on Windows, macOS and Linux with Python 3.10 and 3.13, with DMD, LDC and GDC respectively. Tests that need a D compiler are skipped without one.

PySide6 is kept below 6.12 in `requirements.txt`: version 6.12.0 crashes after about a thousand Qt callbacks on Python 3.10. Lift the cap once a 6.12.x release passes `tests/test_gui.py`.

## Project layout

```
setup_app.py          Setup window (packs, configure, verify)
launcher_app.py       Launcher window
setup.bat / .sh / .command, launcher.bat / .sh / .command
_common.bat / .sh     Shared by the start files: finds or downloads Python, installs PySide6
cdk / cdk.cmd / cdk.py  The cdk command line (macOS and Linux / Windows / the Python entry point)
devkit/
  packs.py            The packs, with per-system package names. Edit this to add tools.
  installer.py        Detects and installs (winget, MSYS2, Homebrew, apt, dnf, pacman, VS Code)
  languages.py        C, C++ and D: names, extensions, standards. The one place that lists the languages
  dlang.py            What is particular to D: GDC, LDC and DMD, modules, comments, messages
  toolchain.py        Finds the compilers, builds the command line, the run modes, samples, verdicts, the comparison
  runner.c            devkit-run: starts a program and records its peak memory (Linux, macOS)
  project.py          Scans a folder for the launcher's explorer and finds the files with main()
  project_template.py The "New project" templates: CMake for C and C++, DUB for D
  vscode_settings.py  Safe merge into VS Code's settings.json
  configure.py        Git and GitHub actions
  system.py           PATH, processes, terminals, finding tools
  qt.py               Qt (PySide6) theme (light/dark, accents, fonts, icons), shared widgets,
                      the Ctrl+K palette, the New file dialog and the background task runner
  hints.py            Plain-English hints for compiler, linker and crash messages
  editor.py           The launcher's code editor: colours, line numbers, error underlines, find and replace,
                      autocomplete, parameter hints, matching brackets, moving lines, status line
  signatures.py       Parameter hints: the file's own functions and a table of library functions
  codetools.py        Editing helpers, GCC diagnostics, the assembly cleaner, the vectorisation report
  templates.py        The New file (Ctrl+N) templates
  buildplan.py        One build (command, output, options), shared by the launcher and cdk
  cli.py              The cdk commands: run, build, test, watch, bench, compare, asm, vec, debug, exe, new...
  pick.py             Which file "cdk bv" means: fuzzy matching, the last file per folder, the numbered list
  fuzzy.py            Fuzzy matching for the Ctrl+K palette and cdk
  cli_install.py      cdk install-cli / uninstall-cli: the PATH on Windows, macOS and Linux
  fonts/              Inter (SIL Open Font License), used when SF Pro is not installed
examples/             Small programs in C, C++ and D, five of them draw .bmp images
docs/USER_GUIDE.md    Everything the apps do: options, run modes, samples, memory, shortcuts
docs/ARCHITECTURE.md  How the code works, and how to add a run mode, a hint or an option
docs/install/         Install guides with plain commands, one per system
CHANGELOG.md          What changed in each version
docs/banner*.svg      Banner sources, dark and light (the .png files are rendered from them)
docs/social-preview.*  The 1280x640 image for the GitHub social preview
tests/                Unit and off-screen GUI tests: python -m unittest discover tests
tests/programs/       96 programs in C, C++ and D that the tests build and run
.github/workflows/    CI on Windows, macOS and Linux
```

Settings for both apps are stored in `~/.cdevkit/`. If an app crashes, the details are written to `~/.cdevkit/crash.log`.

## Why Qt and not an .exe

Versions up to 1.1.0 used CustomTkinter, which redraws scrolling areas slowly enough to freeze the window. The interface now uses Qt through PySide6: native drawing and smooth scrolling. Installs and builds run in background threads, and their output reaches the window in small batches, so long jobs and chatty programs do not block it. It stays in Python on purpose. A compiled C++ interface would be an .exe, which brings back the SmartScreen warning, and the setup app's job is to install the compiler, so it cannot need one to start.

## Licence

MIT. The bundled Inter font (`devkit/fonts/`) is © The Inter Project Authors, under the SIL Open Font
License 1.1 (`devkit/fonts/OFL-LICENSE.txt`). SF Pro is Apple's and is never shipped: it is only used
when it is already installed on your computer.
