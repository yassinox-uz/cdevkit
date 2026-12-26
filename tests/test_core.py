"""Tests for the non-GUI logic. Run with:  python -m unittest discover tests"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from devkit import codetools, hints, project, project_template, signatures, system, templates, toolchain  # noqa: E402
from devkit.packs import ALL_COMPONENTS, PACKS, install_order  # noqa: E402
from devkit.vscode_settings import merge_settings, toolchain_settings  # noqa: E402

HAS_GCC = shutil.which("gcc") is not None and shutil.which("g++") is not None


class ToolchainTests(unittest.TestCase):
    def test_compare_output_like_a_judge(self):
        self.assertTrue(toolchain.compare_output("1 2 \r\n3\n\n", "1 2\n3")[0])
        same, why = toolchain.compare_output("1\n5\n", "1\n4\n")
        self.assertFalse(same)
        self.assertIn("line 2", why)
        self.assertIn("stops after 1", toolchain.compare_output("1\n", "1\n2\n")[1])
        self.assertIn("extra", toolchain.compare_output("1\n2\n", "1\n")[1])
        # 1.8.0: like USACO's and Codeforces' checkers, spacing between the same words does not count...
        same, why = toolchain.compare_output("1  2\n\n3", "1 2\n3")
        self.assertTrue(same)
        self.assertIn("ignoring spacing", why)
        self.assertTrue(toolchain.compare_output("23\n28\n", "23 28")[0])
        # ...but the words themselves do, and an empty output is named as such.
        self.assertFalse(toolchain.compare_output("12", "1 2")[0])
        self.assertIn("printed nothing", toolchain.compare_output("", "1\n")[1])

    def test_compare_output_ignores_pasted_oddities(self):
        self.assertTrue(toolchain.compare_output("1 2\n", "\ufeff1\u00a02\r\n")[0])
        self.assertTrue(toolchain.compare_output("-5\n", "\u22125\n")[0])     # a typographic minus

    def test_output_diff_shows_the_lines_that_differ(self):
        rows = toolchain.output_diff("1\n2\n3\n", "1\n5\n3\n4\n")
        self.assertEqual(len(rows), 4)
        self.assertIn("line 2", rows[0])
        self.assertIn("5", rows[0])
        self.assertIn("2", rows[1])
        self.assertIn("(nothing more)", rows[3])
        self.assertEqual(toolchain.output_diff("1\n", "1\n"), [])
        self.assertEqual(toolchain.output_diff("".join(f"{i}\n" for i in range(20)), "", 3)[-1], "  ...")

    def test_clean_input_for_a_pasted_sample(self):
        pasted = "\ufeff\n5\u00a0\r\n3 \n8\u202f10\u200b 5\n\n6\n4 6 4 4 6 4\n\n\n"
        self.assertEqual(toolchain.clean_input(pasted), "5\n3\n8 10 5\n\n6\n4 6 4 4 6 4\n")
        self.assertEqual(toolchain.clean_input("4 38"), "4 38\n")         # the last number is read too
        self.assertEqual(toolchain.clean_input(" \n\n"), "")
        self.assertEqual(toolchain.clean_input_bytes(b"\xef\xbb\xbf3\n1 2 3"), b"3\n1 2 3\n")
        self.assertEqual(toolchain.clean_input_bytes("2\r\n8\u00a010\r\n".encode()), b"2\n8 10\n")
        self.assertEqual(toolchain.clean_input_bytes(b"\xff\xfe binary"), b"\xff\xfe binary\n")

    def test_detect_file_io(self):
        d = toolchain.detect_file_io
        self.assertEqual(d('int main(){freopen("paint.in","r",stdin);freopen("paint.out","w",stdout);}'),
                         toolchain.FileIO("paint.in", "paint.out"))
        self.assertEqual(d('std::ifstream fin("cowsignal.in");\nstd::ofstream fout("cowsignal.out");'),
                         toolchain.FileIO("cowsignal.in", "cowsignal.out"))
        self.assertEqual(d('FILE *in = fopen("speeding.in", "r"), *out = fopen("speeding.out", "w");'),
                         toolchain.FileIO("speeding.in", "speeding.out"))
        # The USACO Guide's setIO("name").
        guide = ('void setIO(string s) {\n freopen((s + ".in").c_str(), "r", stdin);\n'
                 ' freopen((s + ".out").c_str(), "w", stdout);\n}\nint main() { setIO("blocks"); }')
        self.assertEqual(d(guide), toolchain.FileIO("blocks.in", "blocks.out"))
        self.assertFalse(d(guide.replace('setIO("blocks")', "setIO()")))
        # Not active: comments, strings, #ifdef LOCAL without -DLOCAL.
        self.assertFalse(d('// freopen("x.in", "r", stdin);\n/* freopen("y.in","r",stdin); */ int main(){}'))
        self.assertFalse(d('puts("freopen(\\"a.in\\", \\"r\\", stdin)");'))
        local = '#ifdef LOCAL\nfreopen("in.txt", "r", stdin);\n#endif\nint main(){}'
        self.assertFalse(d(local))
        self.assertEqual(d(local, "-O2 -DLOCAL").input, "in.txt")
        self.assertEqual(d('#ifndef ONLINE_JUDGE\nfreopen("input.txt","r",stdin);\n#endif').input, "input.txt")
        self.assertEqual(d('#if 0\nfreopen("a.in","r",stdin);\n#else\nfreopen("b.in","r",stdin);\n#endif').input,
                         "b.in")
        self.assertFalse(d("#include <iostream>\nint main(){int n; std::cin >> n;}"))

    def test_stage_input_runs_in_its_own_folder(self):
        io = toolchain.FileIO("paint.in", "paint.out")
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "paint.cpp"
            src.write_text("int main(){}")
            (Path(tmp) / "paint.out").write_text("the expected answer\n")
            # Nothing to read: not run.
            folder, why = toolchain.stage_input(io, src, None)
            self.assertIsNone(folder)
            self.assertIn("paint.in", why)
            # The Input box.
            folder, why = toolchain.stage_input(io, src, b"5\n")
            self.assertEqual(folder, toolchain.io_folder(src))
            self.assertEqual((folder / "paint.in").read_bytes(), b"5\n")
            (folder / "paint.out").write_text("42\n")
            self.assertEqual(toolchain.read_output_file(io, folder), "42\n")
            # paint.in next to the source, when the box is empty; an old answer is removed first.
            (Path(tmp) / "paint.in").write_bytes(b"\xef\xbb\xbf7")
            folder, why = toolchain.stage_input(io, src, b"")
            self.assertEqual((folder / "paint.in").read_bytes(), b"7\n")
            self.assertIsNone(toolchain.read_output_file(io, folder))
            # The expected answer next to the source is never touched.
            self.assertEqual((Path(tmp) / "paint.out").read_text(), "the expected answer\n")
            # A path with a folder in it is left to the program.
            self.assertEqual(toolchain.stage_input(toolchain.FileIO("../data/x.in"), src, b"1")[0], Path(tmp))


    def test_standalone_and_debug_options(self):
        base = toolchain.BuildOptions(language="cpp", optimisation="-O0", debug=True, ub_trap=True)
        cmd = toolchain.build_command("g++", [Path("a.cpp")], Path("dist/a"), toolchain.standalone_options(base))
        self.assertIn("-O2", cmd)
        self.assertNotIn("-g", cmd)
        self.assertNotIn("-fsanitize=undefined", cmd)
        if toolchain.system.IS_MAC:
            self.assertIn("-static-libstdc++", cmd)
        else:
            self.assertIn("-static", cmd)
            self.assertIn("-s", cmd)
        dbg = toolchain.build_command("g++", [Path("a.cpp")], Path("build/a-debug"),
                                      toolchain.debug_options(toolchain.BuildOptions(optimisation="-O3", static=True)))
        self.assertIn("-O0", dbg)
        self.assertIn("-g", dbg)
        self.assertNotIn("-static", dbg)
        self.assertEqual(toolchain.standalone_path(Path("/x/a.c")).parent.name, "dist")
        self.assertIn("-debug", toolchain.debug_path(Path("/x/a.c")).name)

    def test_debugger_command(self):
        self.assertEqual(toolchain.debugger_command("gdb", Path("p"), ["1"]), ["gdb", "-q", "--args", "p", "1"])
        self.assertEqual(toolchain.debugger_command("/usr/bin/lldb", Path("p"), []), ["/usr/bin/lldb", "--", "p"])

    def test_every_run_mode_is_described(self):
        self.assertEqual(len(set(toolchain.MODE_KEYS)), len(toolchain.RUN_MODES))
        for key in toolchain.MODE_KEYS:
            self.assertTrue(toolchain.MODE_TEXT[key] and toolchain.MODE_BUTTON[key] and toolchain.MODE_HELP[key])

    def test_timing_summary(self):
        text = toolchain.timing_summary([0.002, 0.001, 0.003])
        self.assertIn("fastest 1.00 ms", text)
        self.assertIn("median 2.00 ms", text)
        self.assertIn("slowest 3.00 ms", text)

    def test_sample_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "p.cpp"
            src.write_text("int main(){}")
            self.assertEqual(toolchain.sample_files(src), (None, None))
            (Path(tmp) / "p.in").write_text("1")
            (Path(tmp) / "p.ans").write_text("2")
            inp, out = toolchain.sample_files(src)
            self.assertEqual((inp.name, out.name), ("p.in", "p.ans"))

    def test_detect_language(self):
        self.assertEqual(toolchain.detect_language("a.c"), "c")
        self.assertEqual(toolchain.detect_language("a.CPP"), "cpp")
        self.assertEqual(toolchain.detect_language("a.cc"), "cpp")
        self.assertIsNone(toolchain.detect_language("a.py"))

    def test_std_flag(self):
        o = toolchain.BuildOptions(language="c", standard="c99")
        self.assertEqual(toolchain.std_flag(o), "-std=c99")
        o.gnu = True
        self.assertEqual(toolchain.std_flag(o), "-std=gnu99")
        o = toolchain.BuildOptions(language="cpp", standard="c++23", gnu=True)
        self.assertEqual(toolchain.std_flag(o), "-std=gnu++23")

    def test_invalid_standard_falls_back(self):
        o = toolchain.BuildOptions(language="c", standard="c++20")
        self.assertEqual(toolchain.std_flag(o), "-std=c17")

    def test_build_command_flags(self):
        o = toolchain.BuildOptions(language="cpp", standard="c++17", optimisation="-O2", werror=True,
                                   ub_trap=True, static=True, extra_flags="-DX=1 -Iinc")
        cmd = toolchain.build_command("g++", [Path("m.cpp")], Path("out"), o)
        for flag in ("-std=c++17", "-O2", "-g", "-Wall", "-Werror", "-fsanitize=undefined", "-static",
                     "-DX=1", "-Iinc", "m.cpp"):
            self.assertIn(flag, cmd)
        self.assertEqual(cmd[cmd.index("-o") + 1], "out")

    def test_draft_names_for_old_gcc(self):
        o = toolchain.BuildOptions(language="c", standard="c23", gcc_major=13)
        self.assertEqual(toolchain.std_flag(o), "-std=c2x")
        o.gcc_major = 15
        self.assertEqual(toolchain.std_flag(o), "-std=c23")

    def test_describe_exit(self):
        self.assertIn("access violation", toolchain.describe_exit(-1073741819))  # 0xC0000005 signed
        self.assertIn("stack overflow", toolchain.describe_exit(0xC00000FD))
        self.assertEqual(toolchain.describe_exit(3), "exit code 3")

    def test_collect_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("main.cpp", "util.cpp", "notes.txt", "helper.c"):
                (Path(tmp) / name).write_text("")
            main = Path(tmp) / "main.cpp"
            self.assertEqual(toolchain.collect_sources(main, False), [main])
            names = [p.name for p in toolchain.collect_sources(main, True)]
            self.assertEqual(names, ["main.cpp", "util.cpp"])

    @unittest.skipUnless(HAS_GCC, "gcc not installed")
    def test_every_standard_compiles(self):
        progs = {"c": "#include <stdio.h>\nint main(void){puts(\"ok\");return 0;}\n",
                 "cpp": "#include <cstdio>\nint main(){std::puts(\"ok\");}\n"}
        major = toolchain.gcc_major(toolchain.compiler_version("cpp"))
        with tempfile.TemporaryDirectory() as tmp:
            for lang, code in progs.items():
                src = Path(tmp) / ("t.c" if lang == "c" else "t.cpp")
                src.write_text(code)
                for std in toolchain.supported_standards(lang, major):
                    o = toolchain.BuildOptions(language=lang, standard=std, warnings=False, gcc_major=major)
                    out = Path(tmp) / f"t_{lang}_{std.replace('+', 'p')}"
                    cmd = toolchain.build_command(toolchain.find_compiler(lang), [src], out, o)
                    res = subprocess.run(cmd, capture_output=True, text=True)
                    self.assertEqual(res.returncode, 0, f"{std}: {res.stderr}")
                    self.assertEqual(subprocess.run([out], capture_output=True, text=True).stdout.strip(), "ok")

    @unittest.skipUnless(HAS_GCC, "gcc not installed")
    def test_ub_trap_stops_program(self):
        code = "#include <climits>\n#include <cstdio>\nint main(int c, char**){int x = INT_MAX; x += c; std::printf(\"%d\\n\", x);}\n"
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "ub.cpp"
            src.write_text(code)
            out = Path(tmp) / "ub"
            o = toolchain.BuildOptions(language="cpp", standard="c++20", ub_trap=True)
            subprocess.run(toolchain.build_command(toolchain.find_compiler("cpp"), [src], out, o), check=True)
            self.assertNotEqual(subprocess.run([out]).returncode, 0)


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
# file -> minimum standard
EXAMPLE_STANDARDS = {
    "c/01_hello.c": "c89", "c/02_input_sum.c": "c99", "c/03_pointers_structs.c": "c99",
    "c/04_crash_demo.c": "c99", "c/05_image_gradient.c": "c99", "c/06_image_sierpinski.c": "c99",
    "cpp/01_hello.cpp": "c++98", "cpp/02_vectors_algorithms.cpp": "c++11", "cpp/03_classes.cpp": "c++11",
    "cpp/04_cpp20_features.cpp": "c++20", "cpp/05_cpp23_expected.cpp": "c++23",
    "cpp/06_image_mandelbrot.cpp": "c++17", "cpp/07_image_shapes.cpp": "c++17",
    "cpp/08_max_subarray.cpp": "c++11", "c/07_test_cases.c": "c99", "cpp/09_usaco_io.cpp": "c++11",
}
# file -> minimum GCC major, when the library needs more than the -std flag does.
# GCC 11 accepts -std=c++23 but its library has no <expected> yet.
EXAMPLE_MIN_GCC = {"cpp/05_cpp23_expected.cpp": 12}


class ExampleTests(unittest.TestCase):
    @unittest.skipUnless(HAS_GCC, "gcc not installed")
    def test_max_subarray_example_passes_its_samples(self):
        src = EXAMPLES / "cpp" / "08_max_subarray.cpp"
        samples = toolchain.find_samples(src)
        self.assertEqual([s.name for s in samples], ["sample", "2", "3"])
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "ms"
            subprocess.run(["g++", "-std=c++11", "-O2", str(src), "-o", str(exe)], check=True)
            for smp in samples:
                got = subprocess.run([str(exe)], input=smp.input.read_text(), capture_output=True, text=True).stdout
                self.assertTrue(toolchain.compare_output(got, smp.expected.read_text())[0], smp.name)

    @unittest.skipUnless(HAS_GCC, "gcc not installed")
    def test_test_cases_example_passes_its_samples(self):
        src = EXAMPLES / "c" / "07_test_cases.c"
        samples = toolchain.find_samples(src)
        self.assertEqual([s.name for s in samples], ["sample", "2"])
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "tc"
            subprocess.run(["gcc", "-std=c99", "-O2", str(src), "-o", str(exe)], check=True)
            for smp in samples:
                got = subprocess.run([str(exe)], input=smp.input.read_text(), capture_output=True, text=True).stdout
                self.assertTrue(toolchain.compare_output(got, smp.expected.read_text())[0], smp.name)

    @unittest.skipUnless(HAS_GCC, "gcc not installed")
    def test_usaco_example_reads_and_writes_its_files(self):
        src = EXAMPLES / "cpp" / "09_usaco_io.cpp"
        io = toolchain.file_io_for(src)
        self.assertEqual(io, toolchain.FileIO("09_usaco_io.in", "09_usaco_io.out"))
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / src.name
            shutil.copy(src, copy)
            exe = Path(tmp) / "usaco"
            subprocess.run(["g++", "-std=c++11", "-O2", str(copy), "-o", str(exe)], check=True)
            folder, _ = toolchain.stage_input(io, copy, (EXAMPLES / "cpp" / "09_usaco_io.in").read_bytes())
            subprocess.run([str(exe)], cwd=folder, check=True, stdin=subprocess.DEVNULL)
            self.assertTrue(toolchain.compare_output(toolchain.read_output_file(io, folder),
                                                     (EXAMPLES / "cpp" / "09_usaco_io.out").read_text())[0])

    def test_every_example_is_listed(self):
        found = {str(p.relative_to(EXAMPLES)).replace("\\", "/") for p in EXAMPLES.rglob("*.c*")}
        self.assertEqual(found, set(EXAMPLE_STANDARDS))

    @unittest.skipUnless(HAS_GCC, "gcc not installed")
    def test_examples_compile_without_warnings(self):
        major = toolchain.gcc_major(toolchain.compiler_version("cpp"))
        with tempfile.TemporaryDirectory() as tmp:
            for rel, std in EXAMPLE_STANDARDS.items():
                lang = toolchain.detect_language(rel)
                if std not in toolchain.supported_standards(lang, major):
                    continue
                if major and major < EXAMPLE_MIN_GCC.get(rel, 0):
                    continue
                o = toolchain.BuildOptions(language=lang, standard=std, werror=True, gcc_major=major)
                out = Path(tmp) / Path(rel).stem
                cmd = toolchain.build_command(toolchain.find_compiler(lang), [EXAMPLES / rel], out, o)
                res = subprocess.run(cmd, capture_output=True, text=True)
                self.assertEqual(res.returncode, 0, f"{rel}: {res.stdout}{res.stderr}")

    @unittest.skipUnless(HAS_GCC, "gcc not installed")
    def test_image_example_writes_valid_bmp(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "shapes"
            o = toolchain.BuildOptions(language="cpp", standard="c++17", optimisation="-O2")
            cmd = toolchain.build_command(toolchain.find_compiler("cpp"), [EXAMPLES / "cpp/07_image_shapes.cpp"], out, o)
            subprocess.run(cmd, check=True)
            # The toolchain's own folder first on PATH, as the launcher does: another MinGW's libstdc++ crashes it.
            subprocess.run([out], cwd=tmp, check=True, capture_output=True, env=system.toolchain_env())
            data = (Path(tmp) / "shapes.bmp").read_bytes()
            self.assertEqual(data[:2], b"BM")
            self.assertEqual(int.from_bytes(data[2:6], "little"), len(data))
            self.assertEqual(int.from_bytes(data[18:22], "little"), 640)


class PackTests(unittest.TestCase):
    PLATFORMS = [("windows", None), ("macos", None), ("linux", "apt"), ("linux", "dnf"), ("linux", "pacman")]

    def test_keys_unique_and_requirements_exist(self):
        keys = [c.key for p in PACKS for c in p.components]
        self.assertEqual(len(keys), len(set(keys)))
        for comp in ALL_COMPONENTS.values():
            for req in comp.requires:
                self.assertIn(req, ALL_COMPONENTS)
            src = comp.source("windows")
            if src and src[0] in ("winget",):
                self.assertTrue(comp.probe, comp.key)

    def test_every_platform_gets_a_full_classic_pack(self):
        classic = PACKS[0]
        for platform, manager in self.PLATFORMS:
            keys = {c.key for c in classic.available(platform, manager)}
            for needed in ("gcc", "cmake", "git", "vscode", "ext-cpptools"):
                self.assertIn(needed, keys, f"{platform}/{manager}")
        self.assertIn("msys2", {c.key for c in classic.available("windows", None)})
        self.assertIn("homebrew", {c.key for c in classic.available("macos", None)})
        self.assertNotIn("gdb", {c.key for c in classic.available("macos", None)})  # LLDB there
        self.assertNotIn("ext-codelldb", {c.key for c in classic.available("linux", "apt")})

    def test_github_cli_is_in_extras_everywhere(self):
        extras = next(p for p in PACKS if p.key == "extras")
        for platform, manager in self.PLATFORMS:
            self.assertIn("gh", {c.key for c in extras.available(platform, manager)})

    def test_unknown_linux_distribution_only_offers_extensions_and_scripts(self):
        methods = {c.source("linux", None)[0] for c in ALL_COMPONENTS.values() if c.source("linux", None)}
        self.assertLessEqual(methods, {"vscode", "script"})

    def test_order_puts_programs_first(self):
        for platform, manager in self.PLATFORMS:
            comps = [c for c in ALL_COMPONENTS.values() if c.source(platform, manager)]
            ordered = install_order(comps, platform, manager)
            self.assertEqual(ordered[-1].source(platform, manager)[0], "vscode")
            self.assertNotEqual(ordered[0].source(platform, manager)[0], "vscode")


class MacCompilerTests(unittest.TestCase):
    def test_picks_highest_versioned_gcc(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("g++", "g++-13", "g++-15", "g++-15-extra", "gcc-15"):
                (Path(tmp) / name).write_text("")
            self.assertEqual(Path(toolchain._versioned_gcc("g++", [Path(tmp)])).name, "g++-15")
            self.assertIsNone(toolchain._versioned_gcc("gfortran", [Path(tmp)]))


class InstallerTests(unittest.TestCase):
    def test_hidden_component_is_refused(self):
        from devkit.installer import Installer
        logs = []
        inst = Installer(logs.append, platform="linux", manager="apt")
        self.assertFalse(inst.install(ALL_COMPONENTS["msys2"]))
        self.assertIn("not offered", logs[-1])


class SettingsTests(unittest.TestCase):
    def test_merge_keeps_user_values(self):
        existing = {"C_Cpp.default.cppStandard": "c++17", "editor.fontSize": 15}
        new = toolchain_settings(use_clangd=True)
        merged, changed, kept = merge_settings(existing, new, force={"clangd.path"})
        self.assertEqual(merged["editor.fontSize"], 15)
        self.assertEqual(merged["C_Cpp.default.cppStandard"], "c++17")
        self.assertIn("C_Cpp.default.cppStandard", kept)
        self.assertIn("clangd.path", changed)
        _, changed_again, _ = merge_settings(merged, new, force={"clangd.path"})
        self.assertEqual(changed_again, [])


class TemplateTests(unittest.TestCase):
    def test_render_is_valid(self):
        files = project_template.render("my app!", "cpp", "c++23")
        self.assertIn("project(my_app LANGUAGES CXX)", files["CMakeLists.txt"])
        self.assertIn("CMAKE_CXX_STANDARD 23", files["CMakeLists.txt"])
        for name in ("CMakePresets.json", ".vscode/tasks.json", ".vscode/launch.json"):
            json.loads(files[name])
        c = project_template.render("x", "c", "c89")
        self.assertIn("CMAKE_C_STANDARD 90", c["CMakeLists.txt"])
        self.assertIn("src/main.c", c)

    @unittest.skipUnless(HAS_GCC and shutil.which("cmake") and shutil.which("ninja"), "cmake/ninja missing")
    def test_generated_project_builds(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = project_template.create_project(Path(tmp), "demo", "cpp", "c++20", lambda _: None, git_init=False)
            for args in (["cmake", "--preset", "debug"], ["cmake", "--build", "--preset", "debug"]):
                res = subprocess.run(args, cwd=dest, capture_output=True, text=True)
                self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            out = subprocess.run([dest / "build" / "debug" / "demo"], capture_output=True, text=True).stdout
            self.assertIn("Hello from C++", out)


class ProjectTests(unittest.TestCase):
    """The launcher's explorer: which files show, and which ones define main()."""

    def test_has_main(self):
        yes = ["int main(void) {", "int main(int argc, char **argv)\n{", "int\nmain (void) {",
               "auto main() -> int {", "void main() {", "int main(void) /* entry */ {"]
        no = ["// int main(void) {", "/* int main() { */", 'puts("int main() {");', "int main(void);",
              "x.main() {", "int domain(void) {", "int App::main() {", 'R"(int main(){)"']
        for text in yes:
            self.assertTrue(project.has_main(text), text)
        for text in no:
            self.assertFalse(project.has_main(text), text)

    def test_file_kind(self):
        self.assertEqual(project.file_kind("a.c"), "c")
        self.assertEqual(project.file_kind("a.CPP"), "cpp")
        self.assertEqual(project.file_kind("a.hpp"), "header")
        self.assertEqual(project.file_kind("a.h"), "header")
        self.assertEqual(project.file_kind("CMakeLists.txt"), "other")

    def make_tree(self, root: Path) -> None:
        (root / "src").mkdir()
        (root / "include").mkdir()
        (root / "build").mkdir()
        (root / ".git").mkdir()
        (root / "empty").mkdir()
        (root / "main.c").write_text("int main(void) { return 0; }\n")
        (root / "src" / "maths.c").write_text("int add(int a, int b) { return a + b; }\n")
        (root / "src" / "app.cpp").write_text("int main() {}\n")
        (root / "include" / "maths.h").write_text("int add(int, int);\n")
        (root / "build" / "old.c").write_text("int main(void) {}\n")
        (root / ".git" / "x.c").write_text("int main(void) {}\n")
        (root / "notes.md").write_text("notes\n")

    def test_scan_shows_sources_and_marks_main(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_tree(root)
            scan = project.Scanner().scan(root)
            names = {f.name: f for f in scan.root.files()}
            self.assertEqual(set(names), {"main.c", "maths.c", "app.cpp", "maths.h"})
            self.assertTrue(names["main.c"].runnable)
            self.assertTrue(names["app.cpp"].runnable)
            self.assertFalse(names["maths.c"].runnable)
            self.assertFalse(names["maths.h"].runnable)
            # Folders first, alphabetical; build/, hidden and empty folders are left out.
            self.assertEqual([c.name for c in scan.root.children], ["include", "src", "main.c"])
            self.assertEqual(scan.counts(), {"c": 2, "cpp": 1, "d": 0, "header": 1, "other": 0, "runnable": 2})
            self.assertEqual(scan.first_runnable(), (root / "include").resolve().parent / "src" / "app.cpp")
            self.assertIn("2 can run", scan.summary())
            with_all = project.Scanner().scan(root, all_files=True)
            self.assertIn("notes.md", {f.name for f in with_all.root.files()})

    def test_rescan_sees_an_edit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.c").write_text("int helper(void) { return 1; }\n")
            scanner = project.Scanner()
            self.assertEqual(scanner.scan(root).counts()["runnable"], 0)
            (root / "a.c").write_text("int main(void) { return 0; }\n")     # different size: cache misses
            self.assertEqual(scanner.scan(root).counts()["runnable"], 1)

    def test_scan_stops_at_the_file_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for i in range(12):
                (root / f"f{i:02}.c").write_text("int main(void){}\n")
            old = project.MAX_FILES
            project.MAX_FILES = 5
            try:
                scan = project.Scanner().scan(root)
            finally:
                project.MAX_FILES = old
            self.assertTrue(scan.truncated)
            self.assertEqual(len(list(scan.root.files())), 5)


class HintTests(unittest.TestCase):
    """1.5.0: plain-English hints under GCC's own messages."""

    def test_common_errors_get_a_hint(self):
        cases = {
            "a.cpp:5:5: error: expected ';' before 'return'": "semicolon",
            "a.cpp:3:5: error: 'cout' was not declared in this scope; did you mean 'std::cout'?": "std::cout",
            "a.cpp:3:5: error: 'total' was not declared in this scope": "'total' is unknown",
            "a.c:4:3: warning: implicit declaration of function 'printf'": "#include",
            "a.c:1:10: fatal error: mylib.h: No such file or directory": "mylib.h",
            "/usr/bin/ld: a.o: in function `main': undefined reference to `area'": "'area'",
            "ld: undefined reference to `main'": "no main()",
            "a.c:9:1: warning: control reaches end of non-void function": "return",
            "a.cpp:7:21: warning: comparison of integer expressions of different signedness": "size_t",
            "a.cpp:2:1: error: stray '\\302' in program": "invalid character",
        }
        for line, expected in cases.items():
            found = hints.hints_for([line])
            self.assertTrue(found, line)
            self.assertIn(expected, found[0], line)

    def test_each_hint_once_and_at_most_the_limit(self):
        lines = ["a.cpp:1:1: error: expected ';' before 'x'"] * 5 + [
            f"a.cpp:{i}:1: error: 'v{i}' was not declared in this scope" for i in range(9)]
        found = hints.hints_for(lines, limit=4)
        self.assertEqual(len(found), 4)
        self.assertEqual(sum("semicolon" in h for h in found), 1)

    def test_no_hint_for_clean_output(self):
        self.assertEqual(hints.hints_for(["Saved image.bmp", "✓ Built a in 0.2 s"]), [])

    def test_crash_hints(self):
        self.assertIn("index", hints.crash_hint(toolchain._NTSTATUS[0xC0000005]))
        self.assertIn("recursion", hints.crash_hint(toolchain._NTSTATUS[0xC00000FD]))
        self.assertIn("division", hints.crash_hint("killed by signal SIGFPE"))
        self.assertIsNone(hints.crash_hint("exit code 3"))


class NewFileTemplateTests(unittest.TestCase):
    """1.5.0: New file (Ctrl+N) templates. (Once also named TemplateTests, which hid the
    project-template tests above: two classes with one name, only the second ran.)"""

    def test_names(self):
        self.assertEqual(templates.clean_name("My file", "cpp"), "My_file.cpp")
        self.assertEqual(templates.clean_name("algo.C", "cpp"), "algo.c")
        self.assertEqual(templates.clean_name("  ", "c"), "main.c")
        self.assertEqual(templates.clean_name("../../evil", "c"), "evil.c")     # never leaves the folder

    def test_does_not_overwrite_unless_asked(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = templates.create(Path(tmp), "sum", "cpp_contest")
            self.assertEqual([f.name for f in files], ["sum.cpp", "sum.in", "sum.out"])
            with self.assertRaises(FileExistsError):
                templates.create(Path(tmp), "sum", "cpp_contest")
            templates.create(Path(tmp), "sum", "cpp_hello", overwrite=True)
            self.assertIn("iostream", (Path(tmp) / "sum.cpp").read_text())

    @unittest.skipUnless(HAS_GCC, "gcc missing")
    def test_every_template_compiles_without_warnings(self):
        with tempfile.TemporaryDirectory() as tmp:
            for t in templates.TEMPLATES:
                if t.lang == "d":
                    continue                       # in test_dlang.py
                src = templates.create(Path(tmp), t.key, t.key)[0]
                cc = toolchain.find_compiler(t.lang)
                std = "-std=c17" if t.lang == "c" else "-std=c++17"
                r = subprocess.run([cc, std, "-Wall", "-Wextra", "-Werror", str(src), "-o", str(src.with_suffix(".bin"))],
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, f"{t.key}: {r.stderr}")

    def test_usaco_templates_use_the_file_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            for key in ("cpp_usaco", "c_usaco"):
                src, sample, answer = templates.create(Path(tmp), f"paint_{key}", key)
                self.assertNotIn("{{name}}", src.read_text())
                self.assertEqual(toolchain.file_io_for(src),
                                 toolchain.FileIO(f"paint_{key}.in", f"paint_{key}.out"), key)

    @unittest.skipUnless(HAS_GCC, "gcc missing")
    def test_contest_templates_match_their_answers(self):
        with tempfile.TemporaryDirectory() as tmp:
            for key in ("cpp_contest", "c_contest", "cpp_usaco", "c_usaco"):
                t = templates.BY_KEY[key]
                src, sample, answer = templates.create(Path(tmp), key, key)
                exe = src.with_suffix(".bin")
                subprocess.run([toolchain.find_compiler(t.lang), "-O2", str(src), "-o", str(exe)], check=True)
                io = toolchain.file_io_for(src)
                folder, _ = toolchain.stage_input(io, src, sample.read_bytes())
                out = subprocess.run([str(exe)], input=sample.read_text(), capture_output=True, text=True,
                                     cwd=folder).stdout
                if io.output:
                    out = toolchain.read_output_file(io, folder)
                self.assertTrue(toolchain.compare_output(out, answer.read_text())[0], key)

    @unittest.skipUnless(HAS_GCC, "gcc missing")
    def test_contest_template_matches_its_answer(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, sample, answer = templates.create(Path(tmp), "c", "cpp_contest")
            exe = src.with_suffix(".bin")
            subprocess.run([toolchain.find_compiler("cpp"), "-std=c++17", str(src), "-o", str(exe)], check=True)
            out = subprocess.run([str(exe)], input=sample.read_text(), capture_output=True, text=True).stdout
            self.assertTrue(toolchain.compare_output(out, answer.read_text())[0])


class CodeToolTests(unittest.TestCase):
    """1.5.0: the text logic behind the editor, the assembly view and the vectorisation report."""

    def test_indent_after_an_opening_brace_or_label(self):
        self.assertEqual(codetools.indent_after("int main() {"), "    ")
        self.assertEqual(codetools.indent_after("    if (x) {  // why"), "        ")
        self.assertEqual(codetools.indent_after("    return 0;"), "    ")
        self.assertEqual(codetools.indent_after("public:"), "    ")
        self.assertEqual(codetools.indent_after('    puts("{"); // }'), "    ")   # brace in a string

    def test_closing_brace_dedents_only_blank_starts(self):
        self.assertEqual(codetools.dedent_for_closer("        "), "    ")
        self.assertEqual(codetools.dedent_for_closer("  "), "")
        self.assertIsNone(codetools.dedent_for_closer("    x = 1;"))

    def test_toggle_comment_round_trip(self):
        lines = ["    int a = 1;", "", "        a++;"]
        on = codetools.toggle_comment(lines)
        self.assertEqual(on, ["    // int a = 1;", "", "    //     a++;"])
        self.assertEqual(codetools.toggle_comment(on), lines)
        self.assertEqual(codetools.toggle_comment(["", "  "]), ["", "  "])

    def test_parse_diagnostics_keeps_the_worst_per_line_and_this_file_only(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "a.cpp"
            src.write_text("int main(){}\n")
            lines = [
                "a.cpp: In function 'int main()':",
                "a.cpp:3:5: warning: unused variable 'x' [-Wunused-variable]",
                "a.cpp:3:9: error: 'y' was not declared in this scope",
                f"{src}:7:1: note: in expansion of macro",
                "other.h:2:1: error: something in a header",
                "a.cpp:12: fatal error: missing.h: No such file or directory",
            ]
            diags = codetools.parse_diagnostics(lines, src, Path(d))
        self.assertEqual([(x.line, x.severity) for x in diags], [(3, "error"), (7, "note"), (12, "error")])
        self.assertEqual(diags[0].column, 9)
        self.assertIn("'y' was not declared", diags[0].message)

    def test_clean_assembly_maps_source_lines_and_drops_noise(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "k.c"
            src.write_text("int twice(int x) {\n    return 2 * x;\n}\n")
            asm = "\n".join([
                '\t.file\t"k.c"', "\t.text", '\t.file 1 "k.c"', "\t.globl\ttwice", "\t.type\ttwice, @function",
                "twice:", ".LFB0:", "\t.loc 1 1 18", "\t.cfi_startproc", "\t.loc 1 2 5",
                "\tlea\teax, [rdi+rdi]   # comment", "\t.loc 1 3 1", "\tret", "\t.cfi_endproc",
                "helper_from_header:", '\t.loc 2 9 1', "\tret",
            ])
            out = codetools.clean_assembly(asm, src)
        self.assertEqual(out[0], "twice:")
        self.assertIn("    ; 2: return 2 * x;", out)
        self.assertIn("        lea eax, [rdi+rdi]", out)
        self.assertFalse(any(".cfi" in ln or ".LFB0" in ln or "#" in ln for ln in out))
        self.assertNotIn("helper_from_header:", out)        # no line of k.c inside: left out

    def test_vectorisation_report_one_entry_per_loop(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "v.cpp"
            src.write_text("\n".join(f"line{i}" for i in range(1, 21)) + "\n")
            lines = [
                "v.cpp:9:31: optimized: loop vectorized using 16 byte vectors",
                "v.cpp:9:31: optimized: loop vectorized using 8 byte vectors",
                "v.cpp:14:31: missed: couldn't vectorize loop",
                "v.cpp:15:20: missed: not vectorized: complicated access pattern.",
                "v.cpp:18:5: missed: statement clobbers memory: foo ();",
                "other.h:3:1: optimized: loop vectorized using 16 byte vectors",
            ]
            rep = codetools.vectorisation_report(lines, src, Path(d))
        self.assertEqual([(r.line, r.vectorised) for r in rep], [(9, True), (14, False)])
        self.assertEqual(rep[0].detail, "16 byte vectors")
        self.assertEqual(rep[1].code, "line14")
        self.assertIn("order GCC cannot follow", codetools.explain_reason(rep[1].detail))

    def test_assembly_and_vectorise_commands(self):
        src = Path("/tmp/x/a.cpp")
        opts = toolchain.BuildOptions(optimisation="-O2", debug=False, static=True)
        asm = toolchain.assembly_command("g++", src, toolchain.assembly_path(src), opts)
        self.assertIn("-S", asm)
        self.assertIn("-g", asm)                             # needed to map instructions to lines
        self.assertNotIn("-static", asm)
        self.assertEqual(asm[asm.index("-o") + 1], str(src.parent / "build" / "a.s"))
        vec = toolchain.vectorise_command("g++", src, opts)
        self.assertIn("-O3", vec)
        self.assertNotIn("-O2", vec)
        self.assertIn("-fopt-info-vec-missed", vec)
        self.assertIn("-c", vec)
        self.assertEqual(set(toolchain.NO_RUN_MODES) <= set(toolchain.MODE_KEYS), True)

    def clean_sq(self, asm: str) -> list[str]:
        """clean_assembly on hand-written assembly for a three-line sq(), no compiler needed."""
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "s.c"
            src.write_text("int sq(int x) {\n    return x * x;\n}\n")
            return codetools.clean_assembly(asm, src)

    def test_mac_local_labels_stay_inside_the_function(self):
        # As GCC 16 wrote it on a macOS runner: line 3's "is_stmt 0" arrives before the mul of line 2.
        lines = self.clean_sq('\t.text\nLtext0:\n\t.file 1 "s.c"\n_sq:\nLFB0:\n\t.loc 1 1 15\nLVL0:\n'
                              '\t.loc 1 2 5\n\t.loc 1 3 1 is_stmt 0\n\tmul\tw0, w0, w0\nLVL1:\n\tret\nLFE0:\n')
        self.assertEqual(lines, ["_sq:", "    ; 2: return x * x;",
                                 "        mul w0, w0, w0", "        ret"])

    def test_quoted_function_labels_are_read(self):
        lines = self.clean_sq('\t.text\n\t.file 1 "s.c"\n"sq":\n.LVL0:\n.LFB0:\n'
                              '\t.loc 1 2 5\n\timul\tecx, ecx\n\tret\n')
        self.assertEqual(lines, ["sq:", "    ; 2: return x * x;",
                                 "        imul ecx, ecx", "        ret"])

    def test_clean_assembly_reads_llvm_on_macos(self):
        """LDC on a Mac: its own section names, local labels and ';' comments."""
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "a.d"
            src.write_text("int one() {\n    return 1;\n}\n")
            asm = ('\t.section\t__TEXT,__text,regular,pure_instructions\n'
                   '\t.globl\t__D1a3oneFZi\n'
                   '__D1a3oneFZi:                          ; @_D1a3oneFZi\n'
                   'Lfunc_begin0:\n'
                   '\t.file\t1 "/tmp" "a.d"\n'
                   '\t.loc\t1 2 5 prologue_end\n'
                   'Ltmp0:\n'
                   '\tmov\tw0, #1\n'
                   '\tret\n'
                   '\t.section\t__TEXT,__const\n'
                   'l_data:\n'
                   '\t.long\t7\n')
            out = codetools.clean_assembly(asm, src)
        self.assertEqual(out, ["__D1a3oneFZi:", "    ; 2: return 1;", "        mov w0, #1", "        ret"])

    @unittest.skipUnless(HAS_GCC, "GCC not installed")
    def test_real_assembly_has_source_lines(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "s.c"
            src.write_text("int sq(int x) {\n    return x * x;\n}\n")
            out = toolchain.assembly_path(src)
            out.parent.mkdir()
            cmd = toolchain.assembly_command(toolchain.find_compiler("c"), src, out, toolchain.BuildOptions(language="c", standard="c17",
                                                                                     optimisation="-O2"))
            subprocess.run(cmd, check=True, cwd=d)
            raw = out.read_text()
            lines = codetools.clean_assembly(raw, src)
        self.assertTrue(any(ln.startswith(("sq", "_sq")) for ln in lines))
        self.assertIn("    ; 2: return x * x;", lines, "\nRAW ASSEMBLY:\n" + raw[:3000])
        self.assertTrue(any("imul" in ln or "mul" in ln for ln in lines))


class JudgeTests(unittest.TestCase):
    """1.5.0: all samples, verdicts, memory checks, peak memory, comparing optimisation levels."""

    def touch(self, folder: Path, *names: str) -> None:
        for n in names:
            (folder / n).parent.mkdir(parents=True, exist_ok=True)
            (folder / n).write_text("1\n")

    def test_samples_in_every_layout(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            self.touch(d, "a.cpp", "a.in", "a.out", "a.2.in", "a.2.ans", "a-10.in", "a-10.out", "a_3.in",
                       "a_3.out", "a.9.in",                          # no answer: skipped
                       "tests/1.in", "tests/1.out", "tests/2.in", "tests/2.out")
            names = [s.name for s in toolchain.find_samples(d / "a.cpp")]
        self.assertEqual(names, ["sample", "2", "3", "10", "tests/1", "tests/2"])

    def test_shared_folder_keeps_each_programs_samples(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            self.touch(d, "a.cpp", "b.cpp", "tests/a-1.in", "tests/a-1.out", "tests/b-1.in", "tests/b-1.out")
            self.assertEqual([s.name for s in toolchain.find_samples(d / "b.cpp")], ["tests/b-1"])
            self.touch(d, "c.cpp", "samples/1.in", "samples/1.out", "samples/a-2.in", "samples/a-2.out")
            self.assertEqual([s.name for s in toolchain.find_samples(d / "c.cpp")], ["samples/1"])

    def test_expected_output_alone_runs_with_empty_input(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            self.touch(d, "hello.c", "hello.out")
            (sample,) = toolchain.find_samples(d / "hello.c")
        self.assertIsNone(sample.input)
        self.assertEqual(sample.expected.name, "hello.out")

    def test_verdicts(self):
        R = toolchain.RunResult
        self.assertEqual(toolchain.verdict(R(0, "42\n", 0.01), "42")[0], "AC")
        self.assertEqual(toolchain.verdict(R(0, "41\n", 0.01), "42")[0], "WA")
        self.assertEqual(toolchain.verdict(R(None, "", 2.0, timed_out=True), "42")[0], "TLE")
        self.assertEqual(toolchain.verdict(R(1, "42\n", 0.01), "42")[0], "RE")     # right output, wrong exit
        self.assertEqual(toolchain.verdict(R(None, "", 0), "42")[0], "RE")

    def test_memory_checks_flags(self):
        opts = toolchain.BuildOptions(sanitize=True, static=True, ub_trap=True)
        cmd = toolchain.build_command("g++", [Path("a.cpp")], Path("a"), opts)
        if toolchain.sanitizers_supported():
            self.assertIn("-fsanitize=address,undefined", cmd)
            self.assertNotIn("-static", cmd)                      # the sanitizer runtime is shared only
            self.assertNotIn("-fsanitize-undefined-trap-on-error", cmd)
        else:
            self.assertNotIn("-fsanitize=address,undefined", cmd)
        for variant in (toolchain.standalone_options, toolchain.assembly_options, toolchain.vectorise_options,
                        lambda o: toolchain.compare_options(o, "-O2")):
            self.assertFalse(variant(opts).sanitize)
        env = toolchain.sanitizer_env({})
        self.assertIn("halt_on_error=1", env["ASAN_OPTIONS"])

    def test_sanitizer_hints(self):
        found = hints.runtime_hints(["==9==ERROR: AddressSanitizer: heap-use-after-free on address 0x6",
                                       "x.c:4:9: runtime error: signed integer overflow: 2147483647 + 1",
                                       "SUMMARY: AddressSanitizer: heap-use-after-free x.c:4"])
        self.assertEqual(len(found), 2)
        self.assertIn("after delete", found[0])
        self.assertIn("long long", found[1])
        self.assertEqual(hints.runtime_hints(["all good"]), [])

    def test_compare_table(self):
        rows = toolchain.compare_table([("-O0", [0.4, 0.5, 0.6], 20_000), ("-O2", [0.1, 0.1], 18_000),
                                        ("-O3", [], 0)])
        self.assertIn("speed-up", rows[0])
        self.assertIn("1.0x", rows[1])
        self.assertIn("5.0x", rows[2])
        self.assertIn("failed", rows[3])
        self.assertEqual(toolchain.compare_path(Path("/p/a.cpp"), "-O2").name,
                         "a-O2" + (".exe" if toolchain.system.IS_WINDOWS else ""))

    def test_format_bytes(self):
        fb = toolchain.system.format_bytes
        self.assertEqual(fb(512), "512 B")
        self.assertEqual(fb(1536), "1.5 KB")
        self.assertEqual(fb(3 * 1024 * 1024), "3.0 MB")
        self.assertEqual(fb(None), "?")

    def test_new_modes_are_listed(self):
        for key in ("tests", "compare"):
            self.assertIn(key, toolchain.MODE_KEYS)
            self.assertTrue(toolchain.MODE_HELP[key])

    @unittest.skipUnless(HAS_GCC and sys.platform != "win32", "the helper is for Linux and macOS")
    def test_peak_memory_through_the_helper(self):
        with tempfile.TemporaryDirectory() as d:
            old = toolchain.system.APP_DIR
            toolchain.system.APP_DIR = Path(d)
            try:
                helper = toolchain.memory_helper()
                self.assertIsNotNone(helper)
                self.assertEqual(toolchain.memory_helper(), helper)            # built once
                stats = Path(d) / "s.mem"
                proc = subprocess.Popen([helper, str(stats), sys.executable, "-c",
                                         "x = bytearray(60_000_000); print(len(x))"], stdout=subprocess.PIPE)
                proc.stdout.read()
                rc, peak = toolchain.system.wait_with_usage(proc, stats)
                proc.stdout.close()
                self.assertEqual(rc, 0)
                self.assertGreater(peak, 55_000_000)
                self.assertLess(peak, 150_000_000)        # the program's, not the test runner's
                self.assertFalse(stats.exists())
                crash = subprocess.run([helper, str(stats), sys.executable, "-c", "import os; os.abort()"])
                self.assertEqual(crash.returncode, -6)     # the signal is passed through
                self.assertEqual(subprocess.run([helper, str(stats), sys.executable, "-c",
                                                 "raise SystemExit(7)"]).returncode, 7)
            finally:
                toolchain.system.APP_DIR = old


class EditorHelpTests(unittest.TestCase):
    """Parameter hints, matching brackets, word marks and line moves (the logic, without Qt)."""

    CODE = """#include <stdio.h>
/* not a function: f(x, y) */
static long long gcd(long long a, long long b) { return b ? gcd(b, a % b) : a; }
int add(int, int);
const std::string &Grid::cell(int row, int col) const { return x; }
template <typename T>
T clamp_to(T v, T lo, T hi) { return v; }
int main(void) {
    printf("%d", add(1, 2));
    Point p(1, 2);
    std::cout << twice(3);
    return 0;
}
"""

    def test_functions_of_the_file(self):
        found = {s.name: (s.line, s.params) for s in signatures.file_functions(self.CODE)}
        self.assertEqual(found["gcd"], (3, ["long long a", "long long b"]))
        self.assertEqual(found["add"], (4, ["int", "int"]))
        self.assertEqual(found["Grid::cell"], (5, ["int row", "int col"]))
        self.assertEqual(found["clamp_to"], (7, ["T v", "T lo", "T hi"]))
        self.assertEqual(found["main"], (8, []))
        for wrong in ("f", "printf", "p", "twice"):                 # comment, call, object, stream
            self.assertNotIn(wrong, found)

    def test_call_at_the_cursor(self):
        self.assertEqual(signatures.call_at('printf("a, (b", x'), ("printf", 1))   # string contents ignored
        self.assertEqual(signatures.call_at("gcd(1, add(2, "), ("add", 1))
        self.assertEqual(signatures.call_at("std::sort(v.begin(), v.end(), "), ("std::sort", 2))
        self.assertEqual(signatures.call_at("std::max<int>(a, "), ("std::max", 1))
        for outside in ("if (x", "a[f(1)", "x = 3; y", "f(1); g", "for (int i = 0; "):
            self.assertIsNone(signatures.call_at(outside), outside)

    def test_signatures_and_overloads(self):
        own = signatures.file_functions(self.CODE)
        sigs = signatures.signatures_for("add", own)
        self.assertEqual(sigs[0].line, 4)
        sort = signatures.signatures_for("std::sort", own)
        self.assertEqual(len(sort), 2)
        self.assertEqual(signatures.best_overload(sort, 2), 1)          # the overload with comp
        printf = signatures.signatures_for("printf", own)[0]
        self.assertEqual(printf.param_for(5), 1)                        # every extra argument is "..."
        self.assertIsNone(sort[0].param_for(2))
        self.assertIn("formatted", printf.doc)
        self.assertGreater(len(signatures.LIBRARY), 70)

    def test_matching_bracket(self):
        t = 'int f(int a) { if (x["("]) { g(a); } }'
        self.assertEqual(codetools.matching_bracket(t, 5), (5, 11))
        self.assertEqual(codetools.matching_bracket(t, 13), (13, 37))
        self.assertEqual(codetools.matching_bracket(t, len(t)), (37, 13))   # just after a }
        self.assertIsNone(codetools.matching_bracket("ab", 1))
        self.assertIsNone(codetools.matching_bracket("f(1", 1))           # never closed

    def test_word_at(self):
        self.assertEqual(codetools.word_at("  int total = 0;", 8), (6, 11))
        self.assertIsNone(codetools.word_at("x = 12", 5))                 # a number, not a name
        self.assertIsNone(codetools.word_at("a + b", 2))

    def test_move_and_duplicate_lines(self):
        L = list("abcd")
        self.assertEqual(codetools.move_lines(L, 1, 2, -1), (list("bcad"), 0, 1))
        self.assertEqual(codetools.move_lines(L, 1, 2, 1), (list("adbc"), 2, 3))
        self.assertIsNone(codetools.move_lines(L, 0, 0, -1))
        self.assertIsNone(codetools.move_lines(L, 3, 3, 1))
        self.assertEqual(codetools.duplicate_lines(list("abc"), 1, 1, 1), (list("abbc"), 2, 2))
        self.assertEqual(codetools.duplicate_lines(list("abc"), 0, 1, -1), (list("ababc"), 0, 1))


if __name__ == "__main__":
    unittest.main()
