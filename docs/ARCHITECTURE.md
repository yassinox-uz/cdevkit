# How C/C++ DevKit works

For people changing the code. The user side is in [USER_GUIDE.md](USER_GUIDE.md).

## 1. Map of the code

```
setup_app.py           SetupWindow: packs, configure, verify
launcher_app.py        LauncherWindow + Explorer: options, editor, build, run modes
devkit/
  system.py            OS layer: processes (run_stream, run_capture, kill_tree), PATH, terminals,
                       Settings (~/.cdevkit/<name>.json), wait_with_usage (exit code + peak memory)
  languages.py         LANGUAGES: the table of C, C++ and D (extensions, standards, names, pack)
  dlang.py             D only: finds gdc / ldc2 / dmd, writes their commands, reads modules and messages
  toolchain.py         Pure logic: BuildOptions -> compiler command, standards, rebuild stamps, run modes,
                       samples and verdicts, compare table, memory helper build
  runner.c             devkit-run: starts a program and records its peak memory (Linux, macOS)
  hints.py             Plain-English hints: compiler messages, crashes, sanitizer reports, time-outs
  signatures.py        Parameter hints: the file's functions (regex), the call at the cursor, a library table
  codetools.py         Editing rules, matching brackets, line moves, GCC diagnostics parser, assembly
                       cleaner, vectorisation report
  editor.py            CodeEditor (QPlainTextEdit): colours, gutter, underlines, completion
                       EditorPanel: title bar, find and replace, status line, follows the disk
  qt.py                Theme (palettes, accents, fonts, style sheet, drawn images), symbols,
                       shared widgets (Segmented, Group, SwitchRow, FieldRow, ActivityView, Hud,
                       Console, CommandPalette), TaskRunner
  project.py           Folder scan for the explorer (which files define main())
  templates.py         New file templates
  buildplan.py         Plan (one build fixed in advance), plan_for, compile_plan, read_assembly, record_build, options_from_settings:
                       shared by the launcher and cdk, so both make the same command and reuse each
                       other's executables
  fuzzy.py             fuzzy_score (palette titles) and path_score (file names, word starts count most)
  pick.py              cdk's file choice: path, letters of the name, last file per folder, numbered list
  cli.py               cdk: argparse commands; messages on stderr, the program's output on stdout
  cli_install.py       cdk install-cli: ~/.cdevkit/bin + user PATH (Windows), ~/.local/bin + shell file
  cli_completion.py    cdk completion: Tab completion scripts for bash, zsh and PowerShell (text only)
  packs.py, installer.py, configure.py, vscode_settings.py, project_template.py   setup app
```

Rule of thumb: **`languages.py`, `dlang.py`, `toolchain.py`, `hints.py`, `codetools.py`, `signatures.py`, `project.py`, `buildplan.py`, `fuzzy.py`, `pick.py` and the `cli*.py` files never import Qt**, so they are tested
quickly and without a display (`tests/test_core.py`). Everything that draws lives in `qt.py`, `editor.py` and the
two `*_app.py` files.

## 2. Threads: the TaskRunner

Builds and runs block, so they run on a worker thread. The rule that keeps the window responsive and the app
from crashing:

> Workers never touch widgets and never emit Qt signals carrying Python objects.

`TaskRunner` (`qt.py`) owns one queue. A worker calls:

| Call | Effect |
|---|---|
| `tasks.log(line)` | a line for the Output panel, coloured by `Console.classify` |
| `tasks.raw(chunk)` | program output exactly as printed (no colour) |
| `tasks.ui(fn)` | run `fn` on the UI thread, after the output sent before it |

A `QTimer` on the UI thread empties the queue every 40 ms: it draws at most 60 000 characters per tick (so a
program printing in a tight loop cannot freeze the window), runs the queued calls in order, and finally the job's
`done` callback. Too much waiting output is dropped from the oldest end, with a note.

**Since 1.5.0 the timer sleeps** when the queue is empty and no job runs: the idle launcher went from 30 timer
wake-ups a second to 6. `_push` wakes it: directly on the UI thread, or through
`QMetaObject.invokeMethod(timer, "start", QueuedConnection)` from another thread, which crosses threads with a
slot call and no Python object. (PySide6 6.12.0 corrupts memory when `Signal(object)` crosses threads; that is
also why `requirements.txt` caps PySide6 below 6.12.)

## 3. From F5 to a verdict

```
F5 ─► run(mode)
       ├─ _ready(): not busy? file exists? save the editor, clear the output
       ├─ _command(mode) ─► Plan(cmd, out, sources, opts, file)       (UI thread, fixed for the whole job)
       └─ tasks.run(job)                                              (worker thread)
             ├─ _build_if_needed(plan): toolchain.needs_build() reads build/<name>.stamp.json
             │     └─ _compile(plan): run_stream(gcc ...) ─► diagnostics, hints, stamp with the headers (-MM)
             └─ the mode's job: _run_captured / _run_tests / _run_check / _run_bench / _run_compare / ...
```

`Plan` is built on the UI thread when the button is pressed, so choosing another file or option while a build
runs cannot change what is being built.

**Rebuild check.** After a build, `build/<name>.stamp.json` records the command line, the compiler version and every
header the sources include (from `gcc -MM`). F5 rebuilds when any of them changed, not only when the `.c` file is
newer.

**Running a program** goes through `_popen`. With `measure=True` (Run here, Check, Test all) it starts the program
through `devkit-run` on Linux and macOS (see 4). Each run has a `_Limit`: a `threading.Timer` that kills the
process group when the time limit runs out and sets `fired`.

**Verdicts** (`toolchain.verdict`) turn a `RunResult(rc, output, seconds, peak_bytes, timed_out)` and the
expected text into `AC`, `WA`, `TLE` or `RE`. `compare_output` ignores spaces at line ends, blank lines and `\r`,
and accepts the same whitespace-separated words in other spacing, like USACO's and Codeforces' checkers;
`output_diff` lists the lines that differ for a Wrong answer.

**Input** goes through `toolchain.clean_input` (the Input box: pasted oddities such as non-breaking spaces and a
BOM removed, a final newline added) or `clean_input_bytes` (sample files: BOM and final newline only).

**File input/output** (USACO). `toolchain.detect_file_io` reads the source with comments removed and the simple
`#ifdef` branches resolved against the `-D` flags, and finds `freopen`, `ifstream`/`ofstream`, `fopen` and the
USACO Guide's `setIO("name")`. A program with a `FileIO` runs in `io_folder()` (`build/files/<name>/`):
`stage_input` writes the input there (or refuses to run when there is none), and `read_output_file` reads the
answer back, which Check and Test all judge instead of stdout. The launcher (`_io_folder`) and `cdk`
(`io_folder`) share these functions.

**Samples** (`toolchain.find_samples`) are collected from the layouts listed in the user guide, keyed by the
resolved path of the expected file so a pair is never counted twice. In a shared `tests/` folder, files named
`<other program>-N.in` are left to that program.

**D** follows the same path; four things differ, all in `dlang.py` and called from `toolchain` and `buildplan`:

- *Three compilers.* `family()` tells GDC (GCC's flags) from LDC and DMD (their own). `option_problems` and
  `mode_problem` say what a compiler cannot do; the launcher greys those switches out with the reason, and
  `effective_options` drops them. `own_flags` translates extra flags written DMD's way.
- *No headers.* An imported module must be compiled too, so `local_modules` follows the imports and `plan_for`
  adds the files to the command. They are then in `Plan.sources`, which is what the rebuild check looks at.
- *Messages.* `compile_plan` passes each line through `gcc_style`, so `a.d(2,5): Error: x` becomes
  `a.d:2:5: error: x` and colours, underlines and double-clicks need no second version.
- *Nothing is switched off for speed.* `-release` (no bounds checks) is never added: a program must not behave
  differently because it was optimised.

## 4. Measuring peak memory

On Linux, `ru_maxrss` of a child process includes the memory of the process that forked it, until the child
calls `exec`: the kernel keeps the old address space's high-water mark (`setmax_mm_hiwater_rss`), and it does
this for `vfork` and `posix_spawn` too. Measured from the launcher, every program "used" the 200+ MB of Python and
Qt. So:

1. `toolchain.memory_helper()` compiles `devkit/runner.c` once with the user's GCC into
   `~/.cdevkit/bin/devkit-run-<sha256 of the source>` (a changed source gets a new name, so it is rebuilt).
2. `_popen` runs `devkit-run <stats file> <program> <args>`. The helper is a few KB: what it adds to the fork is
   negligible.
3. The helper `fork`s, `exec`s the program, `wait4`s it and writes `ru_maxrss` to the stats file (KB on Linux,
   bytes on macOS). It returns the same exit code, or re-raises the same signal, so `describe_exit` still says
   *killed by signal SIGSEGV*. It sets its own core-file limit to 0 first, so a crash leaves at most one core
   file, the program's.
4. `system.wait_with_usage(proc, stats_file)` reads and deletes the file.

On Windows, a process's handle stays valid after it exits, so `K32GetProcessMemoryInfo` reads
`PeakWorkingSetSize` without any helper.

The process group is unchanged (`start_new_session=True` puts helper and program in one group), so Stop and the
time limit kill both.

## 5. The look

**Palettes.** `PALETTES["dark" | "light"]` hold Apple's system colours; `ACCENTS` the 8 accent colours.
`apply_theme(appearance, accent)` writes the current values into module globals (`ui.OK`, `ui.TEXT`...), builds
the style sheet (`_style`), draws the switch, chevron and check images once per appearance and accent into
`~/.cdevkit/theme/<look>-<accent>/`, styles the Windows title bars, then emits `theme_events.changed`. Widgets
that paint their own colours (console, dots, icons, the editor) listen to that signal.

**Fonts.** SF Pro when installed (always on macOS), else the bundled Inter (`devkit/fonts/`, SIL OFL), Inter
Display for titles; hinting off for Mac-like shapes. SF Pro is never shipped: Apple's licence forbids it.

**Symbols.** `symbol(name)` draws line icons in the spirit of SF Symbols with `QPainter` at 3x. `set_symbol`
also gives each button a dimmed icon for its disabled state.

**Grouped lists.** The options panel is built from `Group` (an inset rounded surface), `SwitchRow` (title, detail,
switch on the right; a click anywhere toggles) and `FieldRow` (title and a control, side by side or stacked).
Hairlines between rows are painted by `Group.paintEvent`, not made of widgets: Qt re-applies the style sheet to
every widget on a theme change, so each widget saved makes switching faster. Call `group.refresh()` after hiding
rows.

**ActivityView** is Xcode's activity view (file, state, progress) in the middle of the toolbar.
**Hud** is a child widget, not a window, so it never takes the focus: a card with a drop shadow inside a host
with an opacity effect (Qt allows one graphics effect per widget), faded with `QPropertyAnimation`.

## 6. The editor

`CodeEditor` is a `QPlainTextEdit`:

- `CodeHighlighter` colours a line with a few regular expressions, then a small scanner for strings and comments
  (block state 1 = inside `/* */`, 2 = inside a D `` `raw string` ``, 10 + n = inside n nested `/+ +/`). Each
  language has its words in `WORDS`.
- The gutter is painted in `paint_gutter`; underlines are `ExtraSelection`s rebuilt on cursor moves.
- **Completion** is a `QCompleter` in popup mode with an unsorted model: the file's own names first, then keywords
  and `LIBRARY_NAMES`. The word list is rebuilt only when `document().revision()` changed, and the word being
  typed is cut out first (otherwise `coun` would suggest itself). `keyPressEvent` gives Enter, Tab and Esc to the
  popup when it is open, then calls `_key` (the editing rules), then updates the list.

- **Parameter hints** (`SignatureHelp`, a child `QFrame` of the editor, so it never takes the focus). After `(`,
  `,` or `)` the editor takes up to 4 000 characters before the cursor and asks `signatures.call_at` which call it
  is in: comments and string contents are blanked first (`_strip_comments_and_strings`, which keeps line breaks
  so line numbers stay right), then it walks back counting brackets and the commas at depth 0. A `;`, `{` or `[`
  at depth 0 means "not in a call". `signatures_for` returns the file's own function first (read with one regular
  expression by `file_functions`, cached by document revision), then the library's overloads; `best_overload`
  picks the first with a parameter for the current argument (`...` takes all the rest). The card sits above the
  cursor line, or below it when there is no room. Calls (`printf("x");`), objects (`Point p(1, 2);`) and streams
  (`cout << f(x)`) are not mistaken for declarations: every parameter must look like `type name`, a known type,
  or contain `*`, `&`, `::`, `<` or `[`.
- **Marks.** A 120 ms single-shot timer restarts on every cursor move; when it fires, `codetools.matching_bracket`
  (on 20 000 characters each side, strings and comments blanked) and a whole-word regex over the text (at most
  300 hits, files under 400 KB) give the bracket pair and the other uses of the name, drawn as `ExtraSelection`s.
- **Moving lines** is `codetools.move_lines` / `duplicate_lines` on a list of lines, then one `insertText` over the
  affected lines inside an edit block, so one undo reverts it.

`EditorPanel` adds the title bar, the find and replace bar (`QTextDocument.find` with case and whole-word flags;
*All* runs inside one `beginEditBlock` so one undo reverts it), the status line, the atomic save (write a
temporary file, then rename) and the `QFileSystemWatcher` that reloads after an outside save.

## 7. Performance notes

Measured off screen with `tests/test_gui.py`-style scripts, 1.4.0 → 1.5.0:

| What | before | 1.5.0 | Change |
|---|---|---|---|
| Timer wake-ups per second, idle | 30 | 6 | the output timer sleeps |
| Typing 25 characters in Extra flags (folder of 300 files, *Compile every file*) | 183 ms | 29 ms | the preview no longer builds a `Path` per argument; the source list is cached until the folder changes |
| Theme switch with 5 000 lines of output | 60 ms | about 120 ms | slower: more widgets to restyle (grouped lists); the console is recoloured in place, so program output stays plain |

The flood tests in `tests/test_gui.py` fail if the window stops responding for more than 0.5 s while output
pours in or a 2 400-file folder is scanned.

## 8. Adding things

**A run mode.** Add `(key, menu text, button text, help)` to `toolchain.RUN_MODES`; handle `key` in
`LauncherWindow.run` (the `jobs` dict, or a branch before it if it does not build the normal executable); say in
`_mode_changed` which rows it shows; give it an icon in `_palette_items`; add a test.

**A hint.** Add `(regex, text)` to `hints.RULES` (compiler), `CRASH_HINTS` (exit descriptions) or
`RUNTIME_RULES` (program output: sanitizer reports, uncaught D exceptions). The most specific pattern goes first. Add a case to `tests/test_core.py`.

**An option.** A field on `BuildOptions`, its flags in `build_command`, a `switch(...)` row in `_build_panel`
(saved automatically under its key), the value in `options()`.

**A library function for the parameter hints.** One line in `signatures._LIBRARY_SPECS`:
`("size_t strlen(const char *text)", "Length of a string, without the final \\0.")`. Several entries with
the same name are its overloads, in the order given.

**A template.** An entry in `templates.TEMPLATES`. The test suite compiles every template with
`-Wall -Wextra -Werror`.

**A test program.** A file in `tests/programs/`: see its [README](../tests/programs/README.md).

**A language.** An entry in `languages.LANGUAGES`: the launcher's switch, the mini card, the explorer, the Open
dialog, tab completion and `cdk`'s file search follow. Then what is particular to it: its compiler
(`toolchain.find_compiler`, `build_command`), words (`editor.WORDS`), a library table (`signatures.py`), a
`<key>_hello` template and a pack. `tests/test_dlang.py` shows what to test.

## 9. Tests

```
QT_QPA_PLATFORM=offscreen python -m unittest discover tests     # PowerShell: $env:QT_QPA_PLATFORM="offscreen"
```

| File | Covers |
|---|---|
| `test_core.py` | toolchain, hints, codetools, templates, samples, verdicts, the memory helper |
| `test_dlang.py` | D: the commands for GDC, LDC and DMD, modules, messages, templates; builds through `cdk` |
| `test_programs.py` | the 96 programs in `tests/programs`, in C, C++ and D |
| `test_cli.py` | `cdk`: options, file picking, completion, a real build and run |
| `test_gui.py` | the windows, drawn off screen: every run mode with the real GCC, the editor, the freeze tests |
| `test_build.py`, `test_system.py`, `test_installer.py` | commands, PATH, processes, the packs |

Tests that need GCC, a D compiler, AddressSanitizer or a POSIX system skip themselves when those are missing. CI runs everything
on Windows (DMD), macOS (LDC) and Linux (GDC).
