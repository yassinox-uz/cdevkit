"""Tests for the cdk command line: file picking, fuzzy matching, options, PATH set-up,
and a real build and run when GCC is installed. Run with:  python -m unittest tests.test_cli"""

from __future__ import annotations

import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from devkit import buildplan, cli, cli_install, fuzzy, pick, system, toolchain  # noqa: E402

HAS_GCC = toolchain.find_compiler("cpp") is not None and not toolchain.compiler_info("cpp").is_clang

MAIN = "int main() { return 0; }\n"


class FuzzyTests(unittest.TestCase):
    def test_word_starts_win(self):
        ranked = fuzzy.rank("bv", ["brute_solve.cpp", "bfs_v2.cpp", "main.cpp"])
        self.assertEqual(ranked[0][1], "bfs_v2.cpp")
        self.assertNotIn("main.cpp", [p for _, p in ranked])

    def test_exact_name_and_prefix(self):
        self.assertEqual(fuzzy.rank("main", ["domain.cpp", "main.cpp"])[0][1], "main.cpp")
        self.assertEqual(fuzzy.rank("sol", ["a/console.cpp", "solve.cpp"])[0][1], "solve.cpp")

    def test_folder_letters_count_too(self):
        self.assertEqual(fuzzy.rank("usb", ["bfs.cpp", "usaco/bfs.cpp"])[0][1], "usaco/bfs.cpp")

    def test_tie_is_a_tie(self):
        (a, _), (b, _) = fuzzy.rank("ma", ["main.cpp", "math.cpp"])
        self.assertEqual(a, b)

    def test_no_match_and_empty(self):
        self.assertIsNone(fuzzy.path_score("xyz", "main.cpp"))
        self.assertEqual(fuzzy.path_score("", "main.cpp"), 0)

    def test_palette_score_unchanged(self):
        self.assertGreater(fuzzy.fuzzy_score("mand", "mandelbrot.cpp"), fuzzy.fuzzy_score("mand", "make a standalone"))


class PickTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.old_state = pick.STATE
        pick.STATE = self.root / "state.json"
        for rel in ("main.cpp", "math.cpp", "usaco/bfs_v2.cpp", "build/old.cpp"):
            p = self.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(MAIN)
        (self.root / "helper.cpp").write_text("int helper() { return 1; }\n")   # no main(): never picked
        (self.root / "notes.txt").write_text("x")

    def tearDown(self):
        pick.STATE = self.old_state
        self.tmp.cleanup()

    def resolve(self, query, interactive=False, answers=()):
        replies = list(answers)
        return pick.resolve(query, self.root, interactive=interactive, ask=lambda _: replies.pop(0),
                            out=io.StringIO())

    def test_runnable_files_skip_build_and_helpers(self):
        names = [p.name for p in pick.runnable_files(self.root)]
        self.assertEqual(names, ["main.cpp", "math.cpp", "bfs_v2.cpp"])

    def test_path_and_letters(self):
        self.assertEqual(self.resolve("math.cpp"), self.root / "math.cpp")
        self.assertEqual(self.resolve("bv"), self.root / "usaco" / "bfs_v2.cpp")
        self.assertEqual(self.resolve("usaco"), self.root / "usaco" / "bfs_v2.cpp")   # a folder: its only file

    def test_tie_lists_the_files_in_a_script(self):
        with self.assertRaises(pick.PickError) as ctx:
            self.resolve("ma")
        self.assertIn("main.cpp", str(ctx.exception))
        self.assertIn("math.cpp", str(ctx.exception))

    def test_picker_number_enter_and_letters(self):
        self.assertEqual(self.resolve("ma", True, ["2"]), self.root / "math.cpp")
        self.assertEqual(self.resolve("ma", True, [""]), self.root / "main.cpp")
        self.assertEqual(self.resolve("ma", True, ["th"]), self.root / "math.cpp")
        self.assertEqual(self.resolve("ma", True, ["zzz", "1"]), self.root / "main.cpp")

    def test_cancel(self):
        def ask(_):
            raise EOFError
        with self.assertRaises(pick.PickError):
            pick.resolve("ma", self.root, interactive=True, ask=ask, out=io.StringIO())

    def test_nothing_typed_uses_last_file(self):
        with self.assertRaises(pick.PickError):
            self.resolve(None)                                   # three candidates, no last file
        pick.remember(self.root, self.root / "math.cpp")
        self.assertEqual(self.resolve(None), self.root / "math.cpp")
        (self.root / "math.cpp").unlink()
        (self.root / "main.cpp").unlink()
        self.assertEqual(self.resolve(None), self.root / "usaco" / "bfs_v2.cpp")   # last gone, one left

    def test_errors(self):
        with self.assertRaises(pick.PickError):
            self.resolve("notes.txt")
        with self.assertRaises(pick.PickError) as ctx:
            self.resolve("qqq")
        self.assertIn("main.cpp", str(ctx.exception))


class OptionTests(unittest.TestCase):
    def test_standards(self):
        self.assertEqual(cli.parse_standard("17", "cpp"), ("c++17", False))
        self.assertEqual(cli.parse_standard("c++20", "cpp"), ("c++20", False))
        self.assertEqual(cli.parse_standard("gnu++17", "cpp"), ("c++17", True))
        self.assertEqual(cli.parse_standard("2b", "cpp"), ("c++23", False))
        self.assertEqual(cli.parse_standard("11", "c"), ("c11", False))
        self.assertEqual(cli.parse_standard("c17", "c"), ("c17", False))
        with self.assertRaises(cli.CliError):
            cli.parse_standard("99", "cpp")

    def test_settings_become_options(self):
        opts = buildplan.options_from_settings({"standards": {"cpp": "c++17"}, "optimisation": "-O2",
                                                "warnings": False}, "cpp")
        self.assertEqual((opts.standard, opts.optimisation, opts.warnings), ("c++17", "-O2", False))
        old_gcc = buildplan.options_from_settings({"standards": {"cpp": "c++26"}}, "cpp", gcc_major=11)
        self.assertEqual(old_gcc.standard, toolchain.DEFAULT_STANDARD["cpp"])     # too new for GCC 11

    def test_command_line_shapes(self):
        cli.build_parser()
        self.assertEqual(cli.normalise([], None), ["run"])
        self.assertEqual(cli.normalise(["bv"], None), ["run", "bv"])
        self.assertEqual(cli.normalise(["-O2", "bv"], None), ["run", "-O2", "bv"])
        self.assertEqual(cli.normalise(["t", "x"], None), ["t", "x"])
        self.assertEqual(cli.normalise(["--version"], None), ["--version"])
        self.assertEqual(cli.split_program_args(["r", "a", "--", "-O2", "--", "x"]), (["r", "a"], ["-O2", "--", "x"]))
        args = cli.build_parser().parse_args(["run", "-O2", "-s", "17", "a", "--san"])
        self.assertEqual((args.opt, args.std, args.file, args.san), ("2", "17", "a", True))

    def test_exit_codes(self):
        self.assertEqual(cli.shell_code(3), 3)
        if system.IS_WINDOWS:
            self.assertEqual(cli.shell_code(0xC0000005) & 0xFFFFFFFF, 0xC0000005)
        else:
            self.assertEqual(cli.shell_code(-11), 139)


class InstallTests(unittest.TestCase):
    def test_windows_path_entries(self):
        self.assertEqual(cli_install.append_path_entry("C:\\a;C:\\b", "C:\\cdk"), "C:\\a;C:\\b;C:\\cdk")
        self.assertEqual(cli_install.append_path_entry("", "C:\\cdk"), "C:\\cdk")
        self.assertEqual(cli_install.remove_path_entry("C:\\a;C:\\cdk;C:\\b", "C:\\cdk"), "C:\\a;C:\\b")
        self.assertIn(str(cli_install.ROOT / "cdk.cmd"), cli_install.windows_shim())

    def test_shell_files(self):
        home = Path("/home/x")
        self.assertEqual(cli_install.shell_file("/bin/zsh", home), home / ".zshrc")
        self.assertEqual(cli_install.shell_file("/usr/bin/fish", home).name, "cdevkit.fish")
        self.assertEqual(cli_install.shell_file("", home), home / ".profile")
        self.assertIn("fish_add_path", cli_install.path_line(Path("x.fish")))
        self.assertIn("export PATH", cli_install.path_line(Path(".zshrc")))

    def test_rc_line_added_once_and_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            rc = Path(tmp) / ".zshrc"
            rc.write_text("alias ll='ls -l'")                     # no newline at the end
            line = cli_install.path_line(rc)
            self.assertTrue(cli_install.add_line(rc, line))
            self.assertFalse(cli_install.add_line(rc, line))
            self.assertEqual(rc.read_text().count(cli_install.MARKER), 1)
            self.assertTrue(rc.read_text().startswith("alias ll='ls -l'\n"))
            self.assertTrue(cli_install.remove_lines(rc))
            self.assertEqual(rc.read_text(), "alias ll='ls -l'\n")

    def test_on_path(self):
        self.assertTrue(cli_install.on_path(Path("/usr/bin"), os.pathsep.join(["/x", "/usr/bin"])))
        self.assertFalse(cli_install.on_path(Path("/nowhere"), "/x"))


class CompletionTests(unittest.TestCase):
    """The scripts of `cdk completion`, run by the real shells where they are installed."""

    COMMANDS = {"run": "build if needed, then run", "build": "compile only", "bench": "time it's runs"}

    def folder(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = Path(tmp.name)
        for name in ("bfs_v2.cpp", "main.c", "notes.txt", "my file.cpp"):
            (d / name).write_text("")
        (d / "src").mkdir()
        return d

    def test_every_shell_lists_the_commands(self):
        from devkit import cli, cli_completion
        cli.build_parser()
        for shell in cli_completion.SHELLS:
            text = cli_completion.script(shell, dict(cli.HELP))
            for name in ("run", "build", "cmd", "completion"):
                self.assertIn(name, text, shell)
            self.assertIn(cli_completion.LOAD_HINT[shell], text)

    @unittest.skipUnless(shutil.which("bash"), "bash not installed")
    def test_bash(self):
        from devkit import cli_completion
        d = self.folder()
        (d / "c.bash").write_text(cli_completion.script("bash", self.COMMANDS), newline="\n")
        probe = ('source ./c.bash\n'
                 't() { COMP_WORDS=($1 "$2"); COMP_CWORD=$((${#COMP_WORDS[@]}-1)); _cdk_complete; '
                 'printf "%s|" "${COMPREPLY[@]}"; echo; }\n'
                 't cdk b\nt "cdk run" ""\nt "cdk run" m\n')
        (d / "probe.sh").write_text(probe, newline="\n")
        # The full path: on Windows a bare "bash" starts System32's WSL launcher, not Git's bash.
        r = subprocess.run([shutil.which("bash"), "probe.sh"], cwd=d, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        first, files, m = [set(filter(None, line.split("|"))) for line in r.stdout.splitlines()]
        self.assertEqual(first, {"build", "bench", "bfs_v2.cpp"})
        self.assertEqual(files, {"bfs_v2.cpp", "main.c", "my file.cpp", "src"})     # notes.txt left out
        self.assertEqual(m, {"main.c", "my file.cpp"})

    @unittest.skipUnless(shutil.which("zsh"), "zsh not installed")
    def test_zsh_syntax(self):
        from devkit import cli_completion
        d = self.folder()
        (d / "c.zsh").write_text(cli_completion.script("zsh", self.COMMANDS), newline="\n")
        r = subprocess.run([shutil.which("zsh"), "-n", "c.zsh"], cwd=d, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)

    @unittest.skipUnless(shutil.which("pwsh") or shutil.which("powershell"), "PowerShell not installed")
    def test_powershell(self):
        from devkit import cli_completion
        d = self.folder()
        (d / "c.ps1").write_text(cli_completion.script("powershell", self.COMMANDS), encoding="utf-8-sig")
        probe = (". ./c.ps1\n"
                 "foreach ($line in 'cdk b', 'cdk run ', 'cdk run m') {\n"
                 "  $r = TabExpansion2 -inputScript $line -cursorColumn $line.Length\n"
                 "  ($r.CompletionMatches | ForEach-Object CompletionText) -join '|' }\n"
                 "(TabExpansion2 -inputScript 'cdk ru' -cursorColumn 6).CompletionMatches[0].ToolTip\n")
        (d / "probe.ps1").write_text(probe, encoding="utf-8-sig")
        exe = shutil.which("pwsh") or shutil.which("powershell")
        r = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", "probe.ps1"],
                           cwd=d, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        first, files, m, tip = r.stdout.splitlines()[:4]
        sep = "\\" if os.name == "nt" else "/"
        self.assertEqual(set(first.split("|")), {"build", "bench", "bfs_v2.cpp"})
        self.assertEqual(set(files.split("|")), {"bfs_v2.cpp", "main.c", "'my file.cpp'", "src" + sep})
        self.assertEqual(set(m.split("|")), {"main.c", "'my file.cpp'"})
        self.assertEqual(tip, "build if needed, then run")


@unittest.skipUnless(HAS_GCC, "GCC not installed")
class EndToEndTests(unittest.TestCase):
    """cdk.py in a child process, with its own home folder, so settings are the defaults."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name).resolve()
        self.env = dict(os.environ, HOME=str(self.dir / "home"), USERPROFILE=str(self.dir / "home"),
                        NO_COLOR="1")
        (self.dir / "home").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def cdk(self, *args, stdin=""):
        return subprocess.run([sys.executable, str(ROOT / "cdk.py"), *args], cwd=self.dir, env=self.env,
                              input=stdin, capture_output=True, text=True, timeout=180)

    def test_run_build_test(self):
        (self.dir / "add_two.cpp").write_text(
            "#include <iostream>\nint main(int argc, char**) { long a, b; std::cin >> a >> b;\n"
            "  std::cout << a + b + (argc - 1) << '\\n'; return argc > 2 ? 7 : 0; }\n")
        res = self.cdk("at", stdin="2 3\n")                       # letters of the name, run by default
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.strip(), "5")                 # only the program on stdout
        self.assertIn("Finished", res.stderr)
        res = self.cdk("r", "-q", "--", "x", "y", stdin="1 1\n")  # last file, two program arguments
        self.assertEqual((res.returncode, res.stdout.strip()), (7, "4"), res.stderr)

        (self.dir / "add_two.in").write_text("4 5\n")
        (self.dir / "add_two.out").write_text("9\n")
        (self.dir / "add_two.2.in").write_text("1 1\n")
        (self.dir / "add_two.2.out").write_text("3\n")
        res = self.cdk("test")
        self.assertEqual(res.returncode, 1)
        self.assertIn("Accepted", res.stderr)
        self.assertIn("Wrong answer", res.stderr)

        (self.dir / "bad.cpp").write_text("#include <iostream>\nint main() { std::cout << x; }\n")
        res = self.cdk("build", "bad")
        self.assertEqual(res.returncode, 1)
        self.assertIn("hint:", res.stderr)

    def test_new_and_list(self):
        res = self.cdk("new", "hello.c")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertTrue((self.dir / "hello.c").is_file())
        self.assertEqual(self.cdk("list").stdout.split(), ["hello.c"])
        self.assertEqual(self.cdk("new", "hello.c").returncode, 2)     # never replaced without --force

    def test_cmd_prints_the_command_with_shared_headers(self):
        (self.dir / "CMakeLists.txt").write_text("project(x)\n")
        (self.dir / "common").mkdir()
        (self.dir / "common" / "kutil.hpp").write_text("#pragma once\ninline int k() { return 3; }\n")
        (self.dir / "ex01").mkdir()
        (self.dir / "ex01" / "exercise.cpp").write_text('#include "kutil.hpp"\nint main() { return k(); }\n')
        res = self.cdk("cmd", "ex01/exercise.cpp", "-s", "17")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("-std=c++17", res.stdout)
        self.assertIn("-I" + str(self.dir / "common"), res.stdout)
        self.assertIn("../common", res.stderr)
        self.assertFalse((self.dir / "ex01" / "build").exists(), "cmd must not build")
        res = self.cdk("run", "ex01/exercise.cpp", "-q")      # the header is found: it builds and runs
        self.assertEqual(res.returncode, 3, res.stderr)

    USACO = ('#include <cstdio>\nint main() {\n  if (!freopen("paint.in", "r", stdin)) return 9;\n'
             '  if (!freopen("paint.out", "w", stdout)) return 8;\n'
             '  int t; if (std::scanf("%d", &t) != 1) return 1;\n'
             '  while (t--) { int n; long long s = 0, x; if (std::scanf("%d", &n) != 1) return 1;\n'
             '    for (int i = 0; i < n; i++) { if (std::scanf("%lld", &x) != 1) return 1; s += x; }\n'
             '    std::printf("%lld\\n", s); }\n}\n')
    SAMPLE = "5\n3\n8 10 5\n6\n4 6 4 4 6 4\n3\n0 1 0\n2\n1 2\n3\n10 9 9\n"

    def test_usaco_file_input_and_output(self):
        """1.8.0: a program that reads paint.in and writes paint.out runs in build/files/paint/."""
        (self.dir / "paint.cpp").write_text(self.USACO)
        res = self.cdk("run", "paint")                        # no paint.in anywhere: not run
        self.assertEqual(res.returncode, 2, res.stderr)
        self.assertIn("paint.in", res.stderr)
        (self.dir / "sample.txt").write_text("\ufeff" + self.SAMPLE, encoding="utf-8")   # with a BOM
        res = self.cdk("run", "paint", "-i", "sample.txt")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stdout.split(), ["23", "28", "1", "3", "28"])   # paint.out, shown
        self.assertFalse((self.dir / "paint.out").exists(), "the answer stays in build/files/paint/")
        # cdk test: each sample written to paint.in, paint.out judged; paint.out next to it is kept.
        (self.dir / "paint.in").write_text(self.SAMPLE)
        (self.dir / "paint.out").write_text("23 28\n1\n\n3 28\n")      # other spacing: still accepted
        (self.dir / "paint.2.in").write_text("1\n2\n5 5\n")
        (self.dir / "paint.2.out").write_text("11\n")
        res = self.cdk("test", "paint")
        self.assertEqual(res.returncode, 1, res.stderr)
        self.assertIn("Accepted", res.stderr)
        self.assertIn("line 1", res.stderr)                    # the diff of the wrong answer
        self.assertEqual((self.dir / "paint.out").read_text(), "23 28\n1\n\n3 28\n")
        res = self.cdk("run", "paint", "-q")                   # the box is empty: paint.in is used
        self.assertEqual(res.stdout.split(), ["23", "28", "1", "3", "28"], res.stderr)

    def test_time_limit(self):
        (self.dir / "spin.c").write_text("int main(void) { volatile unsigned long i = 0; for (;;) i++; }\n")
        res = self.cdk("run", "spin", "-t", "0.5")
        self.assertEqual(res.returncode, system.EXIT_TIMEOUT, res.stderr)
        self.assertIn("time limit", res.stderr)


if __name__ == "__main__":
    unittest.main()
