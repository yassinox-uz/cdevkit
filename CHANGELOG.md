# Changelog

All notable changes to C/C++ DevKit. Versions follow [Semantic Versioning](https://semver.org/).

## [1.9.0] - 2026-12-26

D joins C and C++: the same launcher, mini card, `cdk` and setup app, with 96 test programs in the three
languages. New features, nothing removed, so a minor version.

### Added
- **D, next to C and C++.** `.d` files build, run, test, benchmark and show their assembly in the launcher, the
  mini card and `cdk`, with GDC, LDC or DMD, whichever is installed.
  - The modules a file imports are found near it, compiled with it, and rebuilt when they change.
  - DMD's and LDC's messages are shown in GCC's form, so errors are underlined and open with a double-click.
    Hints explain the common ones, and the exceptions a program stops with.
  - The editor knows D: colours (with nested `/+ +/` comments and raw strings), autocomplete, parameter hints.
  - USACO file input and output (`File("x.in")`) is recognised, as in C and C++.
  - What a D compiler cannot do is greyed out or refused, with the reason. See *What differs for D* in the README.
- **D language pack** in the setup app: the compiler (DMD on Windows, LDC on macOS, GDC on Linux), DUB and the
  code-d extension. **New project** makes a DUB project; **Verify** tests D when it is installed.
- **Templates**: hello, competitive programming, USACO, struct, tests and an empty file in D; tests with `assert` in C.
- **7 examples in D**, and **96 test programs** in C, C++ and D in `tests/programs`: 20 problems solved in each
  language, and 12 programs per language that check its features.

### Changed
- The languages are described in one place (`devkit/languages.py`): the launcher, the card, `cdk` and the setup
  app read the same names, extensions and standards.
- The launcher and `cdk` compile and read assembly with the same code (`devkit/buildplan.py`).
- The compiler shown at the top of the launcher is the one of the chosen language.
- The explorer's summary names only the languages a folder uses.

### Fixed
- macOS: with Homebrew's LLVM installed (LDC brings it), GCC could link with LLVM's `dsymutil`, which crashed on
  some builds. LLVM's folder now comes after the system's tools.
- macOS on Apple silicon: **Show assembly** cut instructions off at `#`, losing their numbers.
- A new file named `x.d` with a C++ template, or the opposite, gets the extension of its language.

## [1.8.0] - 2026-12-20

Input that works the way contest problems give it: USACO's file input and output, samples pasted from a web
page, several test cases, and answers that differ only in spacing. Also the mini card. New features, nothing
removed, so a minor version.

### Fixed
- **USACO-style programs printed nothing and could hang.** A program that reads `paint.in` and writes
  `paint.out` (`freopen("paint.in", "r", stdin)`, `ifstream fin("paint.in")`, `fopen`, or the USACO Guide's
  `setIO("paint")`) never saw the Input box. Without a `paint.in`, `cin >> t` failed, `t` held garbage and the
  program looped until stopped, and its answers went to a file nobody showed. The launcher and `cdk` now spot
  these calls and run the program in `build/files/<name>/`. The Input box (or `cdk -i FILE`, or `paint.in` next
  to the source) is written to its input file, and its output file is shown in the Output panel. *Check* and
  *Test all samples* judge that file. A `paint.out` kept next to the source as the expected answer is never
  overwritten. With no input anywhere, the program is not run, and the message says what to do.
  `#ifdef LOCAL` (without `-DLOCAL`), comments and strings do not count; `#ifndef ONLINE_JUDGE` does.
- **Samples pasted from a web page or a PDF.** Non-breaking and other wide spaces, zero-width characters, a
  BOM and typographic minus signs (`−5`) made `scanf` and `cin` stop early. The Input box and the samples now
  reach the program as plain text, with spaces at line ends and blank lines at the start and the end dropped,
  and a final newline added. Blank lines between test cases are kept: `cin` and `scanf` skip them, and a
  program that reads lines still sees them.
- **A `.in` file saved by Notepad with a BOM**, or holding a pasted non-breaking space, broke `cin >> n` in
  *Check*, *Test all samples* and `cdk test`. Sample files are now cleaned like the Input box.

### Added
- **Answers that differ only in spacing are accepted**, as USACO's and Codeforces' checkers accept them:
  `23 28` against `23` and `28` on two lines, extra spaces or blank lines. The verdict says *ignoring
  spacing and blank lines*. Different words are still a *Wrong answer*.
- **Wrong answer shows the lines that differ**, expected above got, up to 6 in *Check* and 3 per test in
  *Test all samples* and `cdk test`. An empty output is named as such: *the program printed nothing*.
- **The Input box says what it holds**, *11 lines, 21 values*, and where it goes (*sent to stdin* or
  *written to paint.in*). It grows with what is pasted (3 to 12 lines), and so does Expected output.
- **A hint when nothing was read**: a run that printed nothing with an empty Input box says to paste the sample.
- **`cdk -p` / `--paste`**: the clipboard as the program's input (`run`, `watch`, `bench`, `compare`): copy the
  sample from the problem's page, then `cdk -p`. It uses PowerShell on Windows, `pbpaste` on macOS, and
  `wl-paste`, `xclip` or `xsel` on Linux.
- **New file templates**: *Competitive programming (C)* (scanf/printf, several test cases), and *USACO, file
  input/output* in C++ (the USACO Guide's `setIO`) and C (`freopen`). Each comes with a `.in` sample and its
  `.out` answer, and opens `<name>.in` with the name you give it.
- **Examples**: `c/07_test_cases.c` (several test cases, two samples, one with blank lines and numbers past
  `int`) and `cpp/09_usaco_io.cpp` (USACO file input and output).
- **Mini card** (toolbar button or `Ctrl+Shift+M`, `launcher.bat --mini`): a small window, on top by default,
  to build and run C and C++ files beside VS Code.

### Changed
- `launcher.bat` passes its arguments on to the launcher, as `launcher.sh` does.
- `cdk test`, `run`, `bench` and `compare` read input files the same way as the launcher (BOM dropped, final
  newline added).

### Tests
- File input/output detection (freopen, streams, fopen, `setIO`, `#ifdef`, comments), the run folder and the
  expected answer left alone, pasted text cleaning, the spacing-tolerant comparison and the diff. End to end:
  the launcher with a pasted sample and with a USACO program in Run here, Check and Test all, `cdk run -i` and
  `cdk test` on a USACO program, and every new template and example against its answer.

## [1.7.0] - 2026-12-12

Tab completion for `cdk`, and a fix for the first start on Windows with a very recent Python.

### Added
- **`cdk completion bash|zsh|powershell`**: prints a script that makes Tab complete the commands and the
  C/C++ files and folders (other files are left out). PowerShell shows each command's description. Loaded
  from `$PROFILE`, `~/.bashrc` or `~/.zshrc`; nothing is written for you. `install-cli` mentions it.

### Fixed
- **Windows**: the first start (setup, launcher or `cdk`) failed with *Could not install the Qt interface*
  when the newest Python installed was 3.15: `py -3` picked it, and the Qt release the app is tested with
  has no build for it. The start file now prefers Python 3.13 down to 3.10, and if Qt still cannot be
  installed it uses the private Python 3.12 instead of stopping, as the macOS and Linux start file already did.
- **macOS, Linux**: `shell_file("")` read `$SHELL` instead of meaning "no known shell" (`~/.profile`),
  which failed the tests on CI runners where `$SHELL` is bash.

### Tests
- The completion scripts run in the real bash and PowerShell where installed (zsh: syntax check), with
  a folder of C, C++ and other files, a name with a space and a subfolder.

## [1.6.0] - 2026-12-12

A command line, `cdk`, for Windows, macOS and Linux; headers in another folder found by themselves; a
shorter options column in the launcher. New features, nothing removed, so a minor version.

### Added
- **`cdk`**: build, run, test, watch, benchmark, compare, assembly, vectorisation report, debug, standalone
  executable, new file from a template, list, and `doctor`. It uses the launcher's saved options, and
  `-s`, `-O`, `--san`, `--flags`... override them for one command.
- **No full file names**: `cdk` alone runs the file last run in the folder (or the only one with a `main()`);
  `cdk bv` runs the best fuzzy match (`bfs_v2.cpp`), where letters at the start of a word count most. Equal
  matches show a numbered list that more letters narrow; a script gets the list and exit code 2 instead.
- **`cdk watch`**: rebuild and run, or test with `-T`, on every save of the file or a header it includes.
- **`cdk cmd`**: prints the GCC command on stdout without building (`--for exe|debug|asm|vec` for the
  other builds), with the folder to run it from.
- **`cdk install-cli` / `uninstall-cli`**: puts the command on the PATH without administrator rights
  (user PATH on Windows; `~/.local/bin` and the shell's start-up file on macOS and Linux). `--dry-run` shows
  the changes first.
- Messages on stderr, the program's output on stdout; the program's exit code is cdk's; Ctrl+C stops the
  program and cdk reports it.
- **Headers in another folder are found**: `#include "kutil.hpp"` with the header in `../common/` (a course
  laid out for CMake's `target_include_directories`) failed with *No such file or directory*. The launcher
  and `cdk` now look for each missing quoted header in the folders around the file, up to the project root,
  and add `-I` for it. The rebuild check follows those headers too.
- **Launcher, Command box**: colours (compiler and files bright, flags quiet, `-I` folders in the accent
  colour), paths relative to the file (`-I../common`, `build/a.exe`), no line break inside a path, and a
  **Copy** button that copies the exact command with full paths.

### Changed
- **Launcher, options column**: one line per option; what each one does moved into its tooltip. *Language*
  and *Compiler checks* became one *Compiler* group. *Treat warnings as errors*, *GNU extensions*, *Compile
  every file in the folder*, *Static link*, *Explain errors*, *Extra flags* and the editor switches are
  folded under **More options** (remembered). *Source file* is now *File*, *What F5 does* is *F5 runs*,
  with a one-line description of each mode (the full one on hover). A long folder path is shortened in the
  middle instead of widening the column.
- The build plan (`Plan`, the rebuild record) moved from `launcher_app.py` to `devkit/buildplan.py`, and the
  fuzzy matcher from `devkit/qt.py` to `devkit/fuzzy.py`, so the launcher and `cdk` share them.
- `_common.sh` skips its Qt check when `CDEVKIT_NO_QT_CHECK=1` (set by `cdk`, which needs no display).

### Tests
- `tests/test_cli.py`: fuzzy matching, file choice (ties, the numbered list, the last file), standards,
  argument shapes, PATH and shell-file edits, and a real build, run, test and time limit with GCC.
- CI runs `cdk` through `cdk` / `cdk.cmd` on all three systems.
- `tests/test_build.py`: header folders (found, closest copy wins, nothing added when not needed, a real
  build); `cdk cmd` end to end; the Command box's relative paths and the *More options* fold.

## [1.5.2] - 2026-12-05

A bug-fix release for **Show assembly** on macOS, which 1.5.1 did not fully fix.

### Fixed
- **macOS**: *Show assembly* put the instructions of a statement under a later line (the `return x * x;`
  multiplication appeared under the closing brace). An `is_stmt 0` line marker no longer replaces a statement
  line that has no instruction yet.

### Tests
- The macOS regression test now uses assembly taken from a macOS runner, and the real-compiler test prints
  the raw assembly when it fails.

## [1.5.1] - 2026-12-05

A bug-fix release: the **Show assembly** run mode on Windows and macOS, and saving from the editor on
Windows. No new features.

### Fixed
- **Windows, GCC 16**: *Show assembly* reported `0 instructions` and showed no code. GCC 16 writes function
  labels in quotes (`"sq":`), which were not recognised as functions.
- **macOS**: *Show assembly* lost source lines and put code under the wrong heading. Local labels without a
  leading dot (`LVL0:`, `LFB0:`) were read as the start of a new function. (Source lines could still be
  wrong on macOS: see 1.5.2.)
- **Windows, editor**: saving could fail with *Access is denied* while the file was briefly locked, leaving
  the changes unsaved (and *Run again on every save* did nothing). The save is now retried for about a second.

### Tests
- The template and assembly tests use the compiler the app finds (Homebrew GCC on macOS) instead of plain
  `gcc` / `g++`, which are Apple Clang there and have no `bits/stdc++.h`.
- Two new tests feed macOS-style and quoted-label assembly to the cleaner, so both bugs are caught on every
  platform without that compiler.

## [1.5.0] - 2026-11-30

Name: **1.5.0 "Aqua"**. A new look, a built-in editor with autocomplete and parameter hints, a judge that tests
every sample, time and memory figures, memory checks and new run modes. Nothing you relied on changes, so a
minor version.

### Added
- **Mac-style interface** for both apps: Apple's system colours, 12 px rounded cards, segmented controls with a raised
  selected item, switches instead of tick boxes, focus rings, Finder-blue folders, chevrons drawn for combo boxes,
  spin boxes and the explorer, and line icons in the spirit of SF Symbols on the toolbar and the setup sidebar.
- **Appearance**: Automatic (follows the system and switches live), Light or Dark, and 8 accent colours. The ◐ button in
  the launcher's toolbar and at the bottom of the setup sidebar; shared by both apps (`~/.cdevkit/appearance.json`).
- **Fonts**: SF Pro / SF Pro Display when installed (always on macOS), otherwise **Inter** / Inter Display, now bundled
  in `devkit/fonts/` (SIL OFL). *Font* in the appearance menu can force Inter or the system font. Monospace text
  prefers SF Mono, then JetBrains Mono, Cascadia Mono, Consolas.
- **Windows title bar** in the app's appearance (dark or light), with rounded corners on Windows 11.
- **Ctrl+K command palette** (also Ctrl+P, Ctrl+Shift+P, and the *Search* button): fuzzy search over the open folder's
  files, recent files, run modes, standards, optimisation levels, options, appearance and accent colours.
- **Ctrl+N New file** (and the *New* button): 8 templates (C++ program, C program, competitive programming with
  `.in`/`.out` samples, C++ class, C++ with assert tests, C arrays and functions, empty C, empty C++). The file is
  created in the open folder, selected, and runs with F5. An existing file is never replaced without asking.
- **Errors explained in plain English**: after a failed build, up to four `hint:` lines (one per distinct problem)
  for about 40 common GCC and linker messages; after a crash, a hint about its likely cause (segmentation fault,
  stack overflow, division by zero, abort, undefined-behaviour trap). *Explain errors in plain English* in
  *Compiler checks* turns it off.
- **Output text size**: Ctrl+= / Ctrl+- / Ctrl+0, remembered.
- **Built-in code editor** above the output (`devkit/editor.py`): C / C++ colouring with Xcode's colours
  (follows the appearance), line numbers, current line, auto-indent after `{`, `(`, `[`, `case ...:` and
  `public:`, `}` that steps back on an empty line, closing brackets typed for you and typed over, `Tab` /
  `Shift+Tab` on a block, `Ctrl+/` comments, `Ctrl+F` find bar (counts matches, wraps around), `Ctrl+G` go
  to line, `Ctrl+S` save. Files keep their line endings (CRLF stays CRLF); saving writes a temporary file then
  renames it, so a crash never leaves half a file. Files over 3 MB are left to VS Code.
- **F5 and Ctrl+B save first.** A file that cannot be saved is not built.
- **Diagnostics in the editor**: after each build, errors and warnings for the shown file get a wavy
  underline from GCC's column to the end of the line, a coloured dot in the margin and a tooltip. A failed
  build scrolls to the first error. Editing the text removes the marks (their line numbers may no longer be
  right); the next build brings them back.
- **Double-clicking an error** opens it in the editor, at the line and column; another source file of the
  folder becomes the current file, a header is shown without changing what F5 builds. VS Code remains the
  fallback for anything else.
- **Follows the disk**: when VS Code or any other program saves the file, the editor reloads it, keeping
  the cursor and the scroll position. Unsaved changes are never replaced: the editor says the disk changed.
- **Unsaved changes** are asked about (Save / Don't save / Cancel) before showing another file and before
  closing the window.
- **Run again on every save** (in *Run*): each save, from the editor or from VS Code, runs F5 again; a run
  still going is stopped first.
- **Show assembly** run mode: `-S` with your options, `-g` for the line map and Intel syntax on x86. The
  output drops directives and unused labels, prints `; 12: code` above the instructions of line 12, leaves out
  functions that hold no line of your file, and demangles C++ names with `c++filt` when it is there.
- **Vectorisation report** run mode: `-O3 -fopt-info-vec-optimized -fopt-info-vec-missed`, one line per loop
  (✓ with the vector width, ✗ with the reason translated for the common cases), then a count.
- Palette (Ctrl+K): *Save*, *Find in the file*, *Go to line...* and the two new run modes.
- **Test all samples** run mode: runs every sample next to the file (`<name>.in` + `.out` / `.ans`,
  `<name>.2.in`, `<name>-3.in`, `<name>_4.in`..., a `tests/`, `samples/`, `test/`, `sample/`, `data/` or
  `<name>/` folder, USACO's `1.in` + `1.out`) and gives each a verdict: *Accepted*, *Wrong answer* with the first
  differing line, *Time limit exceeded* or *Runtime error* with the last lines printed. A table shows the time and
  the peak memory of every test, then `✓ All 3 tests passed` or `error: 2 of 5 tests passed`. In a shared
  `tests/` folder, `<other program>-1.in` is left to the other program.
- **Time limit** (in *Run*): stops a program after N seconds and says *time limit exceeded*, with a hint. Used by
  *Run here*, *Check* and *Test all* (10 s per test when none is set).
- **Peak memory** after every run (*Run here*, *Check*, *Test all*): `peak memory 3.4 MB`. Windows reads the
  process's peak working set. Linux and macOS start the program through `devkit-run` (`devkit/runner.c`, compiled
  once with your GCC into `~/.cdevkit/bin`), because measuring from the launcher counted the launcher's own
  memory (a forked child inherits it until `exec`).
- **Memory checks** (Linux and macOS): AddressSanitizer and UndefinedBehaviorSanitizer
  (`-fsanitize=address,undefined -fno-omit-frame-pointer`). Out-of-bounds accesses, use after free, double free,
  leaks, signed overflow, bad shifts and null pointers stop the program with the line, and a hint explains the
  report in plain words (15 new sanitizer hints). Greyed out on Windows, where MinGW has no sanitizer runtime.
- **Compare optimisation levels** run mode: builds at `-O0`, `-O2` and `-O3`, runs each *Number of runs* times
  with the Input box, and prints median, fastest, speed-up and executable size, then the fastest level.
- **Find and replace** in the editor: `Ctrl+H` (`Option+Cmd+F` on a Mac, where `Cmd+H` hides the app),
  **Aa** match case, **W** whole words, *Replace* (then next) and *All* (one `Ctrl+Z` undoes it).
- **Autocomplete**: after three letters, the names of your file first, then C / C++ keywords and about 150
  common library names. `Tab` / `Enter` accept, `Esc` closes, `Ctrl+Space` asks. Not inside comments or strings.
  *Suggest names while typing* in the new *Editor* group turns it off.
- **Status line** under the editor: line, column, selection, language, line endings, indentation, encoding.
- **Activity view** in the middle of the toolbar, as in Xcode: the current file, what is happening and a thin
  progress bar (it replaces the status row under the output, which gives the output more room).
- **Notices** (HUD) that fade in at the bottom of the window: *Build Succeeded* (Ctrl+B), *Build Failed*,
  *Accepted*, *Wrong Answer*, *All 3 Tests Passed*, the fastest level.
- New example `examples/cpp/08_max_subarray.cpp` with three samples (a test checks that they pass), and three new things to try in
  `examples/README.md` (Test all, Memory checks, Compare).
- Documentation: [docs/USER_GUIDE.md](docs/USER_GUIDE.md) (every feature, option, run mode and shortcut) and
  [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) (threads, the F5 pipeline, memory measurement, theme, how to add
  a run mode, a hint or an option).
- **Parameter hints**, as in VS Code: type `printf(`, `std::sort(` or a call to one of your own functions and a
  card appears just above the cursor with the function's parameters, the one you are typing in bold and the
  accent colour, and one line saying what it does (or "defined on line 12" for your own). It follows the commas,
  moves to an inner call (`gcd(1, add(2, |`), picks the right overload (`std::sort` with or without a comparison)
  and goes away after the closing bracket or with `Esc`. About 80 library functions are described (stdio,
  stdlib, string, math, `<algorithm>`, `<numeric>`, container members such as `push_back`, `substr`, `at`), and
  every function defined or declared in the file is read on the fly (`devkit/signatures.py`). `Ctrl+Shift+Space`
  shows it on demand; *Show parameter hints* in the *Editor* group turns it off.
- **Matching brackets and the word under the cursor**: put the cursor next to a bracket and it and its partner
  are highlighted (brackets in strings and comments do not count); put it on a name and every other use of that
  name in the file is lightly highlighted, as in VS Code and Xcode. Worked out 120 ms after the cursor stops, so
  typing stays instant.
- **Go to function** (`Ctrl+R`, also in the palette): a searchable list of the functions of the file in the editor,
  with their parameters and line; `Enter` jumps there.
- **Move and duplicate lines**, VS Code's keys: `Alt+Up` / `Alt+Down` move the line (or the selected lines),
  `Shift+Alt+Up` / `Shift+Alt+Down` copy them above or below. One `Ctrl+Z` undoes it.

### Changed
- Toolbar: *Build*, *Run* and *Stop* have icons; shortcuts moved to tooltips. The run button still takes the
  run mode's name.
- The console's colours follow the appearance, including the lines already written.
- The output column is split in two (editor above, command and output below); the split is remembered.
- `system.run_capture` can send text to the program's stdin.
- **Options laid out like System Settings**: captions over rounded grouped lists, the title on the left of each
  row with a short detail under it (the flags it adds), and the switch or control on the right. Clicking anywhere
  on a row flips its switch. Rows that do not apply to the run mode are hidden.
- Toolbar: search and stop are icon buttons; disabled icons are dimmed.
- Palette (Ctrl+K): *Replace in the file*, icons for the run modes; options that are unavailable are not listed.
- Output: lines starting with `✗` are red.
- Version 1.5.0.

### Performance
- The output timer sleeps when nothing runs: 30 → 6 timer wake-ups a second while idle.
- Typing in *Extra flags* with *Compile every file in the folder* on a 300-file folder: 183 ms → 29 ms for
  25 characters (the command preview no longer builds a `Path` for every argument; the source list is cached
  until the folder changes).
- The palette lists the explorer's files without asking the disk about each one.
- Switching the appearance recolours the output in place instead of rewriting it, so a program's own output that
  contains the word "error" now stays plain. A theme switch takes about 120 ms with 5 000 lines of output (60 ms
  in 1.5.0): Qt re-applies the style sheet to the extra widgets of the grouped lists; the hairlines between rows
  are painted rather than widgets to keep that down.

### Fixed
- A program's own output was coloured as compiler errors after an appearance change.
- Two tests of the *New project* CMake template never ran: a second test class with the same name
  (`TemplateTests`) hid them. Renamed; both pass.

### Tests
- 126 to 189 (61 new, and 2 that had never run).
- Look and features: hints for common errors, one hint per problem and the limit, no hint on
  clean output, crash hints, template names, no silent overwrite, every template compiling with
  `-Wall -Wextra -Werror`, the contest template matching its own answer, hints in a real failed build and turned
  off, a new file that runs, the palette finding files and actions, switching appearance without losing the
  output, fuzzy ranking, and the drawn switch images. Editor: auto-indent, closing braces, comment toggling,
  diagnostics parsing (one per line, this file only, fatal errors), the assembly cleaner (on a fixture and on
  a real GCC output), the vectorisation report, the new commands, and in the window: the editor showing the
  file, F5 saving first, underlines after a failed build and the jump from the output, reloading after an
  outside change, the unsaved-changes question, typing with auto-indent and closing braces, run on save, and
  both new run modes with the real GCC.
- Judge and memory, logic: every sample layout, natural order, a shared tests folder,
  an expected file without input, the four verdicts, memory-check flags (and their absence from standalone,
  assembly, vectorisation and comparison builds), sanitizer hints, the comparison table, byte formatting, the
  memory helper (built once, measures the program and not the runner, passes exit codes and signals through).
  Window: Test all with five samples and four verdicts, no samples, the time limit on an endless loop, peak memory,
  an out-of-bounds write caught by Memory checks, Compare with the real GCC, find and replace with undo,
  autocomplete (suggests, accepts, stays quiet in comments, Ctrl+Space), the status line, switch rows and the
  build notice, the sleeping output timer woken from the UI thread and from a worker, and program output staying
  plain after a theme switch.
- Editor help, logic: the functions of a file (definitions, prototypes without names, `Class::method`,
  templates; not calls, object constructions or streams), the call at the cursor (strings, nested calls, array
  indexes, statements), overloads and `...`, matching brackets (strings ignored, never closed), the word at the
  cursor, moving and duplicating lines at the edges. Window: parameter hints following a call through a nested
  call and closing, turned off and asked for with Ctrl+Shift+Space, Go to function, moving and duplicating lines
  with undo, the marks on every use of a name.

## [1.4.0] - 2026-11-28

Name: **1.4.0 "Run modes"**. New features that change nothing you relied on, so a minor version.

### Added
- **Run modes.** *What F5 does*, in the launcher's *Run* section, offers seven ways to run a file:
  - **Run here** (as before) and **Run in a terminal** (replaces the *Run in a separate terminal* checkbox; your old choice is kept).
  - **Make a standalone executable**: `-O2`, stripped and statically linked into `dist/`, not run. **Show executable** opens its folder.
  - **Make a standalone executable and run it**: the same, then started in a terminal without GCC on PATH.
  - **Check against expected output**: compares the output with an *Expected output* box or `<name>.out` / `<name>.ans`, with input from the *Input* box or `<name>.in`. Says *Accepted* or names the first different line.
  - **Benchmark**: runs 2 to 1000 times with the output hidden, shows fastest, median, mean and slowest.
  - **Debug in a terminal**: a `-O0 -g` build opened in GDB (LLDB on macOS).
- The run button is named after the mode (*Run*, *Make exe*, *Check*, *Benchmark*...); the mode is remembered.
- **Run as** submenu in the explorer's right-click menu.
- A moving bar next to the status while something runs.

### Changed
- The explorer scans folders on a background thread. Opening a big folder, a file appearing, or coming back to the window no longer freezes the interface (a 2 400-file folder blocked it for about half a second before, on every return to the window).
- Rescans when the window comes back to the front happen at most once a second, so closing a menu or a dialog no longer triggers one.
- Settings are written to disk once, 0.4 s after the last change, instead of on every click: moving through the tree with the arrow keys stays smooth.
- The tree redraws in one go (no flicker) and scrolls by pixels instead of whole rows; the options panel and the setup pages scroll further per wheel step.
- `dist/` is left out of the explorer, like `build/`.

### Fixed
- Scrolling the options panel with the mouse wheel changed the C/C++ standard when the pointer passed over the list. Lists and number boxes now ignore the wheel until clicked (launcher and setup app).
- Choosing another file while a build ran made the build finish in the new file's folder (wrong header list, wrong working directory). A build now keeps the file it started with.
- The status said *Ready* while the GCC check was still running, and stayed on *Compiling...* when a program could not start.
- A missing terminal emulator on Linux is reported in the Output panel instead of failing silently.

### Tests
- 111 to 125: output comparison, standalone and debug options, sample files, timings, a 2 400-file scan that must not stall the window, the mouse-wheel fix, and off-screen runs of the standalone, check and benchmark modes (the standalone executable is run with an empty environment to prove it needs nothing).

## [1.3.0] - 2026-11-23

### Added
- **Launcher explorer.** *Open folder...* (`Ctrl+Shift+O`) shows a project folder as a tree on the left of the launcher, like VS Code's explorer.
  - C, C++ and header files each have their own icon.
  - A **green dot** marks every file that defines `main()`: the files **F5** can build and run.
  - Click a file to make it the current one; double-click (or `Enter`) opens it in VS Code; right-click for **Run**, **Build**, **Open in VS Code** and **Show in file manager**.
  - Opening a folder selects its first runnable file, so **F5** works straight away.
  - The tree follows the disk: added, renamed and deleted files appear by themselves, and the window rescans when it comes back to the front, so a `main()` added in VS Code gets its dot.
  - `build/`, `cmake-build-*`, hidden and empty folders are left out. **Show other files** lists the rest of the folder too.
  - A summary under the tree counts C, C++ and header files and how many can run.
  - The open folder is remembered between sessions.
- `launcher_app.py <file or folder>` opens a file or a folder directly.
- `CHANGELOG.md`.

### Changed
- The launcher window is wider (1440 x 820 by default, 1180 x 600 at least) to fit the explorer.
- *Edit* is now **Edit in VS Code**; *Open file...* and *Open folder...* sit side by side.
- Context menus use the app's dark theme.
- New screenshot of the launcher in the README.

### Tests
- 103 to 111: `has_main()` on tricky code (comments, strings, raw strings, prototypes, members), folder scanning, skipped folders, the file limit, rescans after an edit, and three off-screen GUI tests of the explorer.

## [1.2.0] - 2026-11-22

### Changed
- The interface moved from CustomTkinter to Qt (PySide6). CustomTkinter froze the window when scrolling.
- Console output is drawn about 25 times a second in slices, with a capped backlog: a program printing 200 000 lines no longer blocks the window.
- Editor habits (format on save...) moved from global VS Code settings to each project; settings backups are dated and the last five kept.

### Added
- **Cancel** button in the setup app; **Stop** in the launcher also stops a build.
- Rebuild stamps (`build/<name>.stamp.json`): the launcher rebuilds when an option, the compiler or an included header changes.
- Windows: MSYS2 goes first on the user PATH, and **Verify** names another MinGW that comes first.
- New projects get a `.clangd` pointing at `build/debug`.
- `uv` pinned to 0.13.9 and checked against its SHA-256.

### Fixed
- A relative file path no longer fails to build.
- Arch Linux uses `pacman -Syu` instead of the unsupported partial upgrade.
- Linux: unknown package names are skipped before the root step; a failed step does not ask for the password again.
- winget progress bars no longer flood the log.
- Every command has a timeout and can be cancelled, with its whole process tree.

### Tests
- 22 to 103, including off-screen GUI tests that measure how long the window stops responding.

## [1.1.0] - 2026-11-22

### Added
- CI on Windows, macOS and Linux (Python 3.10 and 3.13), with a C/C++ smoke test.

## [1.0.0] - 2026-11-21

- First release: setup app (packs, configure, verify) and launcher.

[1.5.2]: https://github.com/yassinox12834/cdevkit/compare/1.5.1...1.5.2
[1.5.1]: https://github.com/yassinox12834/cdevkit/compare/1.5.0...1.5.1
[1.5.0]: https://github.com/yassinox12834/cdevkit/compare/1.4.0...1.5.0
[1.4.0]: https://github.com/yassinox12834/cdevkit/compare/1.3.0...1.4.0
[1.3.0]: https://github.com/yassinox12834/cdevkit/compare/1.2.0...1.3.0
[1.2.0]: https://github.com/yassinox12834/cdevkit/compare/1.1.0...1.2.0
[1.1.0]: https://github.com/yassinox12834/cdevkit/compare/1.0.0...1.1.0
[1.0.0]: https://github.com/yassinox12834/cdevkit/releases/tag/1.0.0
