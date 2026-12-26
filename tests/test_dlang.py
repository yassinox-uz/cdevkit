"""Tests for D: its three compilers' commands, modules, messages, templates, and real builds
through cdk when a D compiler is installed. Run with:  python -m unittest tests.test_dlang"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from devkit import (  # noqa: E402
    buildplan, codetools, dlang, hints, languages, packs, project, project_template, signatures, system,
    templates, toolchain,
)

D_INFO = toolchain.compiler_info("d")
FAMILY = dlang.family(D_INFO.path) if D_INFO.path else ""
# GDC 11 (Ubuntu 22.04) still speaks the D of 2018.
HAS_D = bool(D_INFO.path) and not (FAMILY == dlang.GDC and toolchain.gcc_major(D_INFO.version) < 12)
EXAMPLES = ROOT / "examples" / "d"
SRC, OUT = Path("/w/a.d"), Path("/w/build/a")


def on(name: str):
    """Pretend to be on "windows", "macos" or "linux"."""
    return mock.patch.multiple(system, IS_WINDOWS=name == "windows", IS_MAC=name == "macos",
                               IS_LINUX=name == "linux")


def options(**changes) -> toolchain.BuildOptions:
    return replace(toolchain.BuildOptions(language="d", standard="d2"), **changes)


def command(compiler: str, **changes) -> list[str]:
    return toolchain.build_command(compiler, [SRC], OUT, options(**changes))


class LanguageTableTests(unittest.TestCase):
    def test_every_language_is_complete(self):
        self.assertEqual(list(languages.LANGUAGES), ["c", "cpp", "d"])
        pack_titles = {p.title for p in packs.PACKS}
        for key, lang in languages.LANGUAGES.items():
            self.assertEqual(lang.key, key)
            self.assertIn(lang.default_standard, lang.standards)
            self.assertEqual(languages.BY_LABEL[lang.label], key)
            self.assertIn(f"{key}_hello", templates.BY_KEY)
            self.assertTrue({lang.pack, lang.pack.removesuffix(" pack")} & pack_titles, lang.pack)

    def test_detect(self):
        for name, key in {"a.c": "c", "A.CPP": "cpp", "b.cc": "cpp", "x.D": "d", "a.di": None, "a.h": None,
                          "d": None, "a.py": None}.items():
            self.assertEqual(languages.detect(name), key, name)
        self.assertEqual(project.file_kind("a.di"), "header")

    def test_words_for_the_screen(self):
        self.assertEqual(languages.names(), "C, C++ or D")
        self.assertEqual(languages.extension_list(), ".c, .cpp or .d")
        self.assertIn("*.d", languages.file_filter())

    def test_no_extension_belongs_to_two_languages(self):
        every = [e for lang in languages.LANGUAGES.values() for e in lang.extensions + lang.headers]
        self.assertEqual(len(every), len(set(every)))


class CompilerTests(unittest.TestCase):
    def test_family(self):
        for name, family in {"/usr/bin/gdc-15": "gdc", "x86_64-linux-gnu-gdc": "gdc", "/opt/homebrew/bin/ldc2": "ldc",
                             r"C:\D\ldc2.EXE": "ldc", r"C:\gdc\dmd2\bin64\dmd.exe": "dmd"}.items():
            self.assertEqual(dlang.family(name), family, name)

    def test_version(self):
        self.assertEqual(dlang.parse_version("DMD64 D Compiler v2.114.0\nCopyright"), "2.114.0")
        self.assertEqual(dlang.parse_version("LDC - the LLVM D compiler (1.41.0):\n"), "1.41.0")
        self.assertIsNone(dlang.parse_version("nothing here"))

    def test_gdc_is_preferred_then_ldc_then_dmd(self):
        for present, wanted in ((("gdc", "ldc2", "dmd"), "gdc"), (("ldc2", "dmd"), "ldc2"), (("dmd",), "dmd")):
            with mock.patch.object(system, "find_tool", lambda n, p=present: n if n in p else None):
                self.assertEqual(dlang.find_compiler(), wanted)
        with on("linux"), mock.patch.object(system, "find_tool", lambda n: None):
            self.assertIsNone(dlang.find_compiler())

    def test_missing_compiler_names_the_pack(self):
        self.assertIn("D language pack", toolchain.missing_compiler("d"))
        self.assertIn("Classic pack", toolchain.missing_compiler("c"))


class CommandTests(unittest.TestCase):
    def test_gdc_takes_gcc_flags(self):
        with on("linux"):
            cmd = command("gdc", optimisation="-O2", werror=True, include_dirs=("/w/lib",), extra_flags="-fversion=LOCAL")
        self.assertEqual(cmd[:2], ["gdc", "-O2"])
        for flag in ("-g", "-Wall", "-Wextra", "-Werror", "-I/w/lib", "-fversion=LOCAL"):
            self.assertIn(flag, cmd)
        self.assertEqual(cmd[-2:], ["-o", str(OUT)])
        self.assertFalse([c for c in cmd if c.startswith("-std")])

    def test_flags_are_written_dmds_way_for_every_compiler(self):
        flags = "-version=LOCAL -unittest -debug=3 -I=x"
        for compiler, wanted in {"dmd": ["-version=LOCAL", "-unittest", "-debug=3", "-I=x"],
                                 "ldc2": ["-d-version=LOCAL", "-unittest", "-d-debug=3", "-I=x"],
                                 "gdc": ["-fversion=LOCAL", "-funittest", "-fdebug=3", "-I=x"]}.items():
            cmd = command(compiler, extra_flags=flags)
            for flag in wanted:
                self.assertIn(flag, cmd, compiler)

    def test_dmd(self):
        with on("windows"):
            cmd = command("dmd.exe", optimisation="-O3")
            self.assertIn("-m64", cmd)
            self.assertIn("-L=legacy_stdio_definitions.lib", cmd)     # "undefined symbol: fprintf" without it
        for flag in ("-O", "-inline", "-g", "-wi", f"-of={OUT}"):
            self.assertIn(flag, cmd)
        with on("linux"):
            self.assertNotIn("-L=legacy_stdio_definitions.lib", command("dmd"))
            self.assertNotIn("-O", command("dmd", optimisation="-Og"))

    def test_dmd_warnings_as_errors_without_inline(self):
        """-inline warns about D's own library, and -w would then refuse correct programs."""
        with on("linux"):
            cmd = command("dmd", optimisation="-O2", werror=True)
        self.assertIn("-w", cmd)
        self.assertNotIn("-wi", cmd)
        self.assertNotIn("-inline", cmd)

    def test_ldc(self):
        with on("macos"):
            cmd = command("ldc2", optimisation="-Og", sanitize=True)
        self.assertIn("-O1", cmd)                # ldc2 has no -Og
        self.assertIn("-fsanitize=address", cmd)
        self.assertIn(f"-of={OUT}", cmd)

    def test_bounds_checks_are_never_switched_off(self):
        for system_name in ("windows", "macos", "linux"):
            for compiler in ("gdc", "ldc2", "dmd"):
                with on(system_name):
                    for level in toolchain.OPTIMISATIONS:
                        cmd = command(compiler, optimisation=level)
                        self.assertFalse({"-release", "-frelease", "-boundscheck=off"} & set(cmd))
                    opts = toolchain.standalone_options(options())
                    self.assertNotIn("-release", toolchain.build_command(compiler, [SRC], OUT, opts))

    def test_options_that_mean_nothing_are_dropped_with_a_reason(self):
        with on("linux"):
            for compiler in ("gdc", "dmd"):
                problems = toolchain.option_problems("d", compiler)
                self.assertIn("AddressSanitizer", problems["sanitize"])
                self.assertFalse(toolchain.effective_options(options(sanitize=True, gnu=True), compiler).sanitize)
            self.assertNotIn("sanitize", toolchain.option_problems("d", "ldc2"))
            self.assertEqual(toolchain.option_problems("c"), {})
            self.assertFalse(toolchain.effective_options(options(ub_trap=True), "gdc").ub_trap)

    def test_modes(self):
        self.assertIsNone(toolchain.mode_problem("vec", "c", "gcc"))
        self.assertIsNone(toolchain.mode_problem("vec", "d", "gdc"))
        self.assertIn("GDC", toolchain.mode_problem("vec", "d", "dmd"))
        with on("windows"):
            self.assertIn("PDB", toolchain.mode_problem("debug", "d", "dmd"))
        with on("linux"):
            self.assertIsNone(toolchain.mode_problem("debug", "d", "dmd"))
        self.assertIn("_Dmain", toolchain.debugger_tip("d"))
        for mode in ("run", "exe", "debug", "asm", "vec"):       # none of them may raise, with any compiler
            for compiler in ("gdc", "ldc2", "dmd"):
                plan = buildplan.plan_for(EXAMPLES / "01_hello.d", mode, compiler, [EXAMPLES / "01_hello.d"], options())
                self.assertEqual(plan.cmd[0], compiler)

    def test_dmd_has_two_levels_to_compare(self):
        self.assertEqual(toolchain.compare_levels("d", "dmd"), ["-O0", "-O2"])
        self.assertEqual(toolchain.compare_levels("d", "gdc"), toolchain.COMPARE_LEVELS)

    def test_extra_flags_are_kept_apart(self):
        settings = {"extra_flags": "-DLOCAL", "extra_flags_d": "-version=LOCAL"}
        self.assertEqual(buildplan.options_from_settings(settings, "cpp").extra_flags, "-DLOCAL")
        self.assertEqual(buildplan.options_from_settings(settings, "d").extra_flags, "-version=LOCAL")


class SourceTests(unittest.TestCase):
    def test_strip_noise_keeps_positions(self):
        text = 'a /* x */ b // c\n/+ one /+ two +/ still +/ d "s\\"t" `r\\` r"\\" e'
        clean = dlang.strip_noise(text)
        self.assertEqual(len(clean), len(text))
        self.assertEqual(clean.split(), ["a", "b", "d", '"', '"', "`", "`", 'r"', '"', "e"])
        self.assertIn('"s\\"t"', dlang.strip_noise(text, keep_strings=True))

    def test_has_main(self):
        for code in ("void main() {", "int main(string[] args)\n{", "void main() @safe {", "auto main() => 0;"):
            self.assertTrue(dlang.has_main(code), code)
        for code in ("// void main() {", "/+ /+ +/ void main() {} +/", "void domain() {", 'auto s = "void main() {";',
                     "x.main();", "void main();"):
            self.assertFalse(dlang.has_main(code), code)

    def test_modules(self):
        code = ("module app.start;\nimport std.stdio, a.b : x, y;\nimport io = tools.files;\n"
                "// import no;\nvoid f() { import inner; }\n")
        self.assertEqual(dlang.imported_modules(code), ["std.stdio", "a.b", "tools.files", "inner"])
        self.assertEqual(dlang.module_name(Path("x.d"), code), "app.start")
        self.assertEqual(dlang.module_name(Path("x.d"), "void main() {}"), "x")

    def test_a_file_name_that_is_no_identifier_gets_a_module_line(self):
        self.assertEqual(dlang.module_line("hello"), "")
        self.assertEqual(dlang.module_line("01_hello"), "module m01_hello;\n\n")
        self.assertEqual(dlang.module_line("two-sum"), "module two_sum;\n\n")

    def test_imported_files_are_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for name, code in {"app.d": "import shapes.circle, std.stdio, missing; void main() {}",
                               "shapes/circle.d": "module shapes.circle; import shapes; import app;",
                               "shapes/package.d": "module shapes;", "unused.d": "module unused;"}.items():
                path = root / name
                path.parent.mkdir(exist_ok=True)
                path.write_text(code)
            files, folders = dlang.local_modules([root / "app.d"], [root])
            self.assertEqual([f.relative_to(root).as_posix() for f in files], ["shapes/circle.d", "shapes/package.d"])
            self.assertEqual(folders, [root])

    def test_file_input_and_output(self):
        found = toolchain.detect_file_io('auto f = File("x.in"); auto g = File("x.out", "w");', language="d")
        self.assertEqual(found, toolchain.FileIO("x.in", "x.out"))
        self.assertFalse(toolchain.detect_file_io('/+ File("x.in"); +/ readln();', language="d"))
        self.assertEqual(toolchain.file_io_for(EXAMPLES / "07_usaco_io.d"),
                         toolchain.FileIO("07_usaco_io.in", "07_usaco_io.out"))

    def test_folder_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "run.d").write_text("void main() {}")
            (Path(tmp) / "part.d").write_text("module part;")
            scan = project.Scanner().scan(Path(tmp))
            self.assertEqual(scan.counts()["d"], 2)
            self.assertEqual(scan.first_runnable().name, "run.d")
            self.assertTrue(scan.summary().startswith("2 D, "))


class MessageTests(unittest.TestCase):
    def test_messages_in_gccs_form(self):
        style = dlang.gcc_style
        self.assertEqual(style("bad.d(2,22): Error: oops"), "bad.d:2:22: error: oops")
        self.assertEqual(style(r"C:\a b\bad.d(7): Deprecation: old"), r"C:\a b\bad.d:7: warning: old")
        self.assertEqual(style("a.d(3,1):        `f(int)` declared here"), "a.d:3:1: note: `f(int)` declared here")
        for other in ("bad.d:2:22: error: x", "    int x;", "Error: linker exited with status 1"):
            self.assertEqual(style(other), other)

    def test_the_editor_underlines_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "bad.d"
            file.touch()
            found = codetools.parse_diagnostics([dlang.gcc_style("bad.d(2,5): Error: oops")], file)
        self.assertEqual([(d.line, d.column, d.severity) for d in found], [(2, 5, "error")])

    def hint(self, line: str) -> str:
        return " ".join(hints.hints_for([line]))

    def test_hints_for_both_ways_of_quoting(self):
        for q, r in ("``", "‘’"):
            for message, expected in {
                f"undefined identifier {q}foo{r}": "'foo' is unknown",
                f"{q}writeln{r} is not defined, perhaps {q}import std.stdio;{r} is needed?": "import std.stdio;",
                f"cannot implicitly convert expression {q}3.5{r} of type {q}double{r} to {q}int{r}": "to!int(x)",
                f"found {q}writeln{r} when expecting {q};{r} following expression": "semicolon",
                f"semicolon needed to end declaration of {q}a{r}, instead of {q}b{r}": "semicolon",
                f"unable to read module {q}shapes{r}": "'shapes' cannot be found",
                f"cannot modify {q}immutable{r} expression {q}x{r}": "never change",
            }.items():
                self.assertIn(expected, self.hint(f"a.d:1:1: error: {message}"), message)

    def test_gcc_hints_still_win_for_c(self):
        self.assertIn("semicolon", self.hint("a.c:2:5: error: expected ';' before 'return'"))

    def test_hints_for_programs_that_stop(self):
        for line, word in {
            "core.exception.ArrayIndexError@a.d(4): index [3] is out of bounds": "index",
            r"core.exception.RangeError@C:\my files\a.d(4): Range violation": "associative",
            "std.conv.ConvException@/usr/include/d/std/conv.d(2533): Unexpected 'x'": "number",
            "core.exception.AssertError@a.d(9): Assertion failure": "assert",
        }.items():
            self.assertIn(word, " ".join(hints.runtime_hints([line])), line)
        self.assertEqual(hints.runtime_hints(["mail me@home.d (1) ConvException"]), [])

    def test_library_noise_is_hidden_with_its_code(self):
        """DMD -inline: a warning about std.numeric in a program that calls gcd()."""
        said = ["numeric.d(3011,33): Warning: cannot inline function `std.numeric.gcdImpl!ulong`",
                "private typeof(T.init % T.init) gcdImpl(T)(T a, T b)", "                                ^",
                "a.d(4,5): Warning: mine", "    code", "    ^"]
        plan = buildplan.Plan(["dmd"], Path(tempfile.gettempdir()) / "a", [SRC], options(), Path(tempfile.gettempdir()) / "a.d")

        def fake(cmd, log, **_):
            for line in said:
                log(line)
            return 0
        shown: list[str] = []
        with mock.patch.object(system, "run_stream", fake):
            _, seen = buildplan.compile_plan(plan, shown.append)
        self.assertEqual(shown, ["a.d:4:5: warning: mine", "    code", "    ^"])
        self.assertEqual(seen, shown)

    def test_dmd_listing(self):
        text = ("_D3std5stdio1fFZv:\n0000:\t55\t\tpush\tRBP\n_D1a3sumFAiZi:\n"
                "0000:   55                       push      RBP\n0001:   48 8B EC                 mov       RBP,RSP\n"
                "_Dmain:\n0000:   C3                       ret\n")
        lines = dlang.clean_listing(text, "a")
        self.assertEqual(lines, ["_D1a3sumFAiZi:", "        push RBP", "        mov RBP,RSP", "", "_Dmain:", "        ret"])

    def test_vectorisation_report_without_a_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "a.d"
            file.write_text("x\n")
            said = [f"{file}:0:0: optimized: loop vectorized using 16 byte vectors",
                    f"{file}:1:1: optimized: loop vectorized using 16 byte vectors"]
            self.assertEqual([r.line for r in codetools.vectorisation_report(said, file)], [1])


class EditorTextTests(unittest.TestCase):
    def names(self, code: str) -> list[str]:
        return [s.label() for s in signatures.file_functions(code, "d")]

    def test_functions_of_a_file(self):
        self.assertEqual(self.names("int[] f(T)(T[] a, int n = 0) pure if (isNumeric!T) {\n}\n"
                                    "@safe const(char)[] g(in int[string] m) {\n}\nint h(int x) => x;\n"
                                    "void main() {\n    foreach (i; 0 .. 3) { f(1); }\n    if (x) g(2);\n}\n"),
                         ["int[] f(T[] a, int n = 0)", "@safe const(char)[] g(in int[string] m)", "int h(int x)",
                          "void main()"])

    def test_calls_with_template_arguments(self):
        self.assertEqual(signatures.call_at("to!int(line, "), ("to", 1))
        self.assertEqual(signatures.call_at("values.map!(x => x * 2)("), ("map", 0))
        self.assertIsNone(signatures.call_at("return !("))

    def test_each_language_has_its_own_library(self):
        self.assertTrue(signatures.signatures_for("writeln", [], "d"))
        self.assertFalse(signatures.signatures_for("writeln", [], "cpp"))
        self.assertFalse(signatures.signatures_for("printf", [], "d"))
        for name, sigs in signatures.LIBRARY_D.items():
            self.assertTrue(all(s.doc.endswith((".", ")", "?")) for s in sigs), name)


class TemplateTests(unittest.TestCase):
    def test_every_language_has_the_same_kinds(self):
        for kind in ("hello", "contest", "usaco", "tests"):
            for lang in languages.LANGUAGES:
                self.assertEqual(templates.BY_KEY[f"{lang}_{kind}"].lang, lang)

    def test_names(self):
        self.assertEqual(templates.clean_name("two sum", "d"), "two_sum.d")
        self.assertEqual(templates.clean_name("a.d", "d"), "a.d")
        self.assertEqual(templates.clean_name("a.d", "cpp"), "a.cpp")       # never C++ code in a .d file
        self.assertEqual(templates.clean_name("a.cpp", "d"), "a.d")

    def test_module_line_only_when_needed(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(templates.create(Path(tmp), "1-a", "d_hello")[0].read_text().startswith("module m1_a;"))
            self.assertNotIn("module", templates.create(Path(tmp), "plain", "d_hello")[0].read_text())

    def test_dub_project(self):
        files = project_template.render("My App", "d", "d2")
        dub = json.loads(files["dub.json"])
        self.assertEqual((dub["name"], dub["targetName"]), ("my_app", "My_App"))
        self.assertNotIn("CMakeLists.txt", files)
        self.assertTrue(dlang.has_main(files["source/app.d"]))
        self.assertNotIn("unittest", files["source/app.d"])       # `dub test` leaves this file out
        self.assertIn("unittest", files["source/numbers.d"])
        with on("windows"):
            launch = json.loads(project_template.render("x", "d", "d2")[".vscode/launch.json"])
        self.assertEqual(launch["configurations"][0]["type"], "cppvsdbg")

    def test_pack_on_every_system(self):
        pack = next(p for p in packs.PACKS if p.key == "dlang")
        self.assertFalse(pack.recommended)
        for platform, manager in (("windows", None), ("macos", None), ("linux", "apt"), ("linux", "dnf"), ("linux", "pacman")):
            self.assertIn("dlang", [c.key for c in pack.available(platform, manager)], (platform, manager))


@unittest.skipUnless(HAS_D, "no D compiler installed")
class BuildTests(unittest.TestCase):
    """The whole way, through cdk."""

    @classmethod
    def setUpClass(cls):
        cls.home = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)          # cdk remembers the last file: not in the real home
        cls.env = dict(os.environ, HOME=cls.home.name, USERPROFILE=cls.home.name, PYTHONIOENCODING="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.home.cleanup()

    def setUp(self):
        # Windows can keep a program that has just ended locked for a moment.
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def cdk(self, *args, stdin: str = "") -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(ROOT / "cdk.py"), *args], cwd=self.dir, env=self.env, input=stdin,
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)

    def write(self, name: str, code: str) -> Path:
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(code, encoding="utf-8")
        return path

    def test_new_run_and_no_second_build(self):
        self.assertEqual(self.cdk("new", "1-hi.d").returncode, 0)
        first = self.cdk("run", "1-hi.d", stdin="Ada\n")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn("Hello, Ada!", first.stdout)
        self.assertIn("Built", first.stderr)
        self.assertNotIn("Built", self.cdk("run", "1-hi.d", stdin="Ada\n").stderr)

    def test_a_changed_module_is_rebuilt(self):
        self.write("main.d", "import std.stdio, lib.answer;\nvoid main() { writeln(answer()); }\n")
        self.write("lib/answer.d", "module lib.answer;\nint answer() { return 41; }\n")
        self.assertEqual(self.cdk("run", "main.d").stdout.strip(), "41")
        self.write("lib/answer.d", "module lib.answer;\nint answer() { return 1 + 41; }\n")
        again = self.cdk("run", "main.d")
        self.assertEqual(again.stdout.strip(), "42", again.stderr)

    def test_test_command_on_every_contest_template(self):
        for key in ("d_contest", "d_usaco"):
            templates.create(self.dir, key, key)
            done = self.cdk("test", f"{key}.d")
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            self.assertIn("Accepted", done.stdout + done.stderr)

    def test_extra_flags_reach_the_program(self):
        self.write("v.d", 'import std.stdio;\nunittest { writeln("tested"); }\nvoid main() {\n'
                          '    version (LOCAL) writeln("local");\n}\n')
        done = self.cdk("run", "v.d", "--flags=-version=LOCAL")
        self.assertEqual((done.returncode, done.stdout.strip()), (0, "local"), done.stderr)
        done = self.cdk("run", "v.d", "--flags=-unittest")        # the tests, instead of main()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("tested", done.stdout)

    def test_error_line_and_hint(self):
        self.write("bad.d", "void main() {\n    int x = 3.5;\n}\n")
        done = self.cdk("run", "bad.d")
        self.assertNotEqual(done.returncode, 0)
        self.assertRegex(done.stderr, r"bad\.d:2:\d+: error: ")
        self.assertIn("to!int(x)", done.stderr)

    def test_out_of_bounds_stops_the_program_even_optimised(self):
        self.write("oops.d", "void main(string[] a) {\n    int[] v = [1];\n    v[a.length + 5] = 2;\n}\n")
        done = self.cdk("run", "oops.d", "-O2")
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("oops.d(3)", done.stdout + done.stderr)

    def test_assembly_has_readable_names(self):
        self.write("sums.d", "int sum(int[] v) {\n    int s;\n    foreach (x; v) s += x;\n    return s;\n}\n"
                             "void main() {}\n")
        done = self.cdk("asm", "sums.d")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("ret", done.stdout)
        filt = system.find_tool("c++filt")
        if filt and "GNU" in system.run_capture([filt, "--version"])[1]:   # LLVM's gives less detail
            self.assertIn("sums.sum(int[])", done.stdout)

    def test_vec(self):
        self.write("add.d", "float[1024] a, b;\nvoid main() {\n    foreach (i; 0 .. 1024) a[i] = a[i] + b[i];\n}\n")
        done = self.cdk("vec", "add.d")
        if FAMILY == dlang.GDC:
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertNotIn("add.d:0:", done.stdout)
        else:
            self.assertIn("Install GDC", done.stderr)

    def test_standalone(self):
        self.write("alone.d", 'import std.stdio;\nvoid main() { writeln("on my own"); }\n')
        done = self.cdk("exe", "alone.d")
        self.assertEqual(done.returncode, 0, done.stderr)
        exe = toolchain.standalone_path(self.dir / "alone.d")
        self.assertEqual(subprocess.run([str(exe)], capture_output=True, text=True).stdout.strip(), "on my own")

    def test_every_template_builds_without_warnings(self):
        for t in templates.TEMPLATES:
            if t.lang != "d":
                continue
            with self.subTest(t.key):
                src = templates.create(self.dir, t.key, t.key)[0]
                plan = buildplan.plan_for(src, "run", D_INFO.path, [src], options(werror=True))
                rc, said = buildplan.compile_plan(plan, lambda _: None)
                self.assertEqual(rc, 0, "\n".join(said))

    def test_examples(self):
        import shutil
        shown = {"01_hello.d": "Hello from D!", "02_input_sum.d": "sum = 108", "03_ranges.d": "4 16 36 64 100",
                 "04_structs_classes.d": "first.radius = 2", "05_image_plasma.d": "Saved plasma.bmp",
                 "06_test_cases.d": "", "07_usaco_io.d": ""}
        self.assertEqual(set(shown), {p.name for p in EXAMPLES.glob("*.d")})
        for name, text in shown.items():
            with self.subTest(name):
                for p in EXAMPLES.glob(name[:-2] + ".*"):
                    shutil.copy(p, self.dir)
                src = self.dir / name
                plan = buildplan.plan_for(src, "run", D_INFO.path, [src], options(werror=True, optimisation="-O2"))
                rc, said = buildplan.compile_plan(plan, lambda _: None)
                self.assertEqual(rc, 0, "\n".join(said))
                samples = toolchain.find_samples(src)
                self.assertEqual(bool(samples), text == "")
                if samples:
                    self.assertEqual(self.cdk("test", name).returncode, 0)
                    continue
                run = subprocess.run([str(plan.out)], cwd=self.dir, input="4 8 15\n16 23 42", capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertIn(text, run.stdout)
        image = (self.dir / "plasma.bmp").read_bytes()
        self.assertEqual((image[:2], int.from_bytes(image[2:6], "little")), (b"BM", len(image)))


if __name__ == "__main__":
    unittest.main()
