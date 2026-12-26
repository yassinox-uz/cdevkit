"""Off-screen tests of the Qt interface. Run with:  python -m unittest discover tests

They need PySide6 (skipped otherwise) but no display: Qt draws into memory.
The flood tests are the regression tests for "the window freezes": they measure the
longest time the UI thread was unable to handle events while output pours in."""

from __future__ import annotations

import gc
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    from PySide6.QtCore import QEventLoop, Qt, QTimer
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QApplication, QScrollArea
    HAS_QT = True
except ImportError:            # the toolkit is optional for the logic tests
    HAS_QT = False

from devkit import system, toolchain  # noqa: E402

HAS_GCC = shutil.which("gcc") is not None and shutil.which("g++") is not None
MAX_STALL = 0.5                # seconds the window may stop responding, at most

_tmp_home: tempfile.TemporaryDirectory | None = None
_old_app_dir = system.APP_DIR


def setUpModule():
    global _tmp_home
    _tmp_home = tempfile.TemporaryDirectory()
    system.APP_DIR = Path(_tmp_home.name)      # never touch the real ~/.cdevkit


def tearDownModule():
    system.APP_DIR = _old_app_dir
    if _tmp_home:
        _tmp_home.cleanup()


def app() -> "QApplication":
    from devkit import qt as ui
    return QApplication.instance() or ui.create_app("C/C++ DevKit tests")


class StallMeter:
    """Records the largest gap between ticks of a 10 ms timer on the UI thread."""

    def __init__(self):
        self.worst = 0.0
        self._last = time.perf_counter()
        self._timer = QTimer()
        self._timer.setInterval(10)
        self._timer.timeout.connect(self._tick)

    def _tick(self):
        now = time.perf_counter()
        self.worst = max(self.worst, now - self._last)
        self._last = now

    def start(self):
        self._last = time.perf_counter()
        self._timer.start()

    def stop(self):
        self._timer.stop()


def wait_until(condition, timeout: float = 60) -> bool:
    end = time.perf_counter() + timeout
    while time.perf_counter() < end:
        QApplication.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 20)
        if condition():
            return True
        time.sleep(0.002)
    return False


def collect() -> None:
    """Free dead Qt objects on the UI thread. Left to chance, Python's garbage collector
    may run on a worker thread, and Qt objects with timers must die on their own thread."""
    QApplication.processEvents()
    gc.collect()


def replace_text(editor, text: str) -> None:
    """Like typing it: setPlainText would reset the "unsaved" flag."""
    editor.selectAll()
    editor.insertPlainText(text)


def idle(tasks) -> bool:
    return not tasks.busy and not tasks._pending


@unittest.skipUnless(HAS_QT, "PySide6 not installed")
class ConsoleTests(unittest.TestCase):
    def setUp(self):
        app()
        from devkit import qt as ui
        self.ui = ui
        self.console = ui.Console()

    def tearDown(self):
        del self.console
        collect()

    def test_batch_keeps_order_and_colours(self):
        self.console.append_batch([("line", "$ gcc a.c"), ("line", "a.c:3:1: error: oops"),
                                   ("raw", "par"), ("raw", "tial\n"), ("line", "✓ done")])
        self.assertEqual(self.console.toPlainText(), "$ gcc a.c\na.c:3:1: error: oops\npartial\n✓ done\n")
        doc = self.console.document()
        err_block = doc.findBlockByNumber(1)
        color = err_block.begin().fragment().charFormat().foreground().color().name()
        self.assertEqual(color, self.ui.ERR)

    def test_line_limit_keeps_memory_flat(self):
        self.console.append_batch([("line", f"l{i}") for i in range(12_000)])
        self.assertLessEqual(self.console.document().blockCount(), 5001)
        self.assertIn("l11999", self.console.toPlainText())

    def test_classify(self):
        c = self.ui.Console.classify
        self.assertEqual(c("$ make"), "cmd")
        self.assertEqual(c("main.c:1: warning: unused"), "warn")
        self.assertEqual(c("undefined reference to `f'"), "err")
        self.assertIsNone(c("hello"))


@unittest.skipUnless(HAS_QT, "PySide6 not installed")
class TaskRunnerTests(unittest.TestCase):
    def setUp(self):
        app()
        from devkit import qt as ui
        self.console = ui.Console()
        self.tasks = ui.TaskRunner(self.console)

    def tearDown(self):
        system.reset_cancel()
        wait_until(lambda: idle(self.tasks), 20)
        del self.tasks, self.console
        collect()

    def test_flood_of_lines_does_not_freeze_the_window(self):
        def job():
            for i in range(200_000):
                self.tasks.log(f"line {i} " + "x" * 40)
        meter = StallMeter()
        meter.start()
        self.tasks.run("Flooding...", job)
        self.assertTrue(wait_until(lambda: idle(self.tasks), 120))
        meter.stop()
        text = self.console.toPlainText()
        self.assertIn("line 199999", text)             # the end is always shown
        self.assertLess(meter.worst, MAX_STALL, f"UI thread stalled for {meter.worst:.2f} s")

    def test_skipped_output_is_announced(self):
        self.tasks.MAX_BACKLOG = 1_000
        for i in range(500):
            self.tasks.log(f"line {i}")
        self.tasks.flush(everything=True)
        text = self.console.toPlainText()
        self.assertIn("characters of output skipped", text)
        self.assertIn("line 499", text)
        self.assertNotIn("line 0\n", text)

    def test_output_comes_before_the_done_callback(self):
        seen = []
        self.tasks.run("x", lambda: [self.tasks.log(f"n{i}") for i in range(1000)],
                       lambda _: seen.append(self.console.toPlainText().count("\n")))
        self.assertTrue(wait_until(lambda: idle(self.tasks)))
        self.assertEqual(seen, [1000])

    def test_jobs_queue_and_run_in_order(self):
        order = []
        for i in range(3):
            self.tasks.run(f"job {i}", lambda i=i: order.append(i))
        self.assertTrue(wait_until(lambda: idle(self.tasks)))
        self.assertEqual(order, [0, 1, 2])

    def test_exception_in_job_is_shown_not_raised(self):
        self.tasks.run("boom", lambda: 1 / 0)
        self.assertTrue(wait_until(lambda: idle(self.tasks)))
        self.assertIn("ZeroDivisionError", self.console.toPlainText())

    def test_cancel_stops_the_command_and_the_queue(self):
        ran = []
        self.tasks.run("sleep", lambda: system.run_stream(
            [sys.executable, "-c", "import time; time.sleep(60)"], self.tasks.log, echo=False))
        self.tasks.run("never", lambda: ran.append(1))
        wait_until(lambda: False, 0.7)
        start = time.perf_counter()
        self.tasks.cancel()
        self.assertTrue(wait_until(lambda: idle(self.tasks), 20))
        self.assertLess(time.perf_counter() - start, 15)
        self.assertEqual(ran, [])
        self.assertIn("Cancelled.", self.console.toPlainText())


@unittest.skipUnless(HAS_QT, "PySide6 not installed")
class SetupWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app()
        import setup_app
        cls.window = setup_app.SetupWindow()
        cls.window.show()
        wait_until(lambda: idle(cls.window.tasks), 120)

    @classmethod
    def tearDownClass(cls):
        cls.window.close()
        cls.window.deleteLater()
        wait_until(lambda: False, 0.1)
        del cls.window
        collect()

    def test_every_offered_component_has_a_row(self):
        expected = {c.key for p in __import__("devkit.packs", fromlist=["PACKS"]).PACKS
                    for c in p.available(system.PLATFORM, self.window.manager)}
        self.assertEqual(set(self.window.rows), expected)

    def test_scrolling_the_pages_stays_responsive(self):
        for key, page in self.window.pages.items():
            self.window.show_page(key)
            area = page.findChild(QScrollArea)
            bar = area.verticalScrollBar()
            meter = StallMeter()
            meter.start()
            for i in range(200):
                bar.setValue(bar.maximum() if i % 2 else bar.minimum())
                QApplication.processEvents()
            meter.stop()
            self.assertLess(meter.worst, MAX_STALL, f"{key}: stalled {meter.worst:.2f} s while scrolling")

    def test_cancel_button_only_while_busy(self):
        self.assertTrue(self.window.b_cancel.isHidden())
        self.window.tasks.run("wait", lambda: time.sleep(0.5))
        self.assertFalse(self.window.b_cancel.isHidden())
        self.assertTrue(wait_until(lambda: idle(self.window.tasks)))
        self.assertTrue(self.window.b_cancel.isHidden())

    def test_failed_install_is_not_configured(self):
        from devkit.packs import ALL_COMPONENTS
        comp = next(ALL_COMPONENTS[k] for k in self.window.rows)
        with mock.patch.object(self.window.installer, "install", return_value=False), \
             mock.patch.object(self.window.installer, "post_configure") as post:
            self.window.install_one(comp)
            self.assertTrue(wait_until(lambda: idle(self.window.tasks), 60))
            post.assert_not_called()
        with mock.patch.object(self.window.installer, "install", return_value=True), \
             mock.patch.object(self.window.installer, "post_configure") as post:
            self.window.install_one(comp)
            self.assertTrue(wait_until(lambda: idle(self.window.tasks), 60))
            post.assert_called_once()

    def test_new_project_offers_every_language(self):
        w = self.window
        for label, standard in (("D", "d2"), ("C", "c17"), ("C++", "c++20")):
            w.proj_lang.set_value(label)
            w._proj_lang_changed(label)
            self.assertEqual((w.proj_std.currentText(), w.proj_std.isEnabled()), (standard, label != "D"))

    def test_verify_lists_every_tool(self):
        self.window.check_tools()
        self.assertTrue(wait_until(lambda: idle(self.window.tasks), 120))
        values = [v.text() for _, v in self.window.verify_rows.values()]
        self.assertNotIn("not checked", values)


@unittest.skipUnless(HAS_QT and HAS_GCC, "PySide6 or gcc missing")
class LauncherWindowTests(unittest.TestCase):
    def setUp(self):
        app()
        import launcher_app
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.window = launcher_app.LauncherWindow()
        self.window.mode_box.setCurrentIndex(0)          # settings are shared between tests: start from "Run here"
        self.window.show()
        self.assertTrue(wait_until(lambda: idle(self.window.tasks), 60))

    def tearDown(self):
        self.window.stop()
        wait_until(lambda: idle(self.window.tasks), 20)
        self.window.editor_panel.editor.document().setModified(False)   # no "Save changes?" box
        self.window.close()
        self.window.deleteLater()                 # destroy now, while Qt is running
        wait_until(lambda: False, 0.1)
        del self.window
        collect()
        self.tmp.cleanup()
        system.reset_cancel()

    def source(self, name: str, code: str) -> Path:
        self.window.editor_panel.editor.document().setModified(False)
        path = self.dir / name
        path.write_text(code, encoding="utf-8")
        self.window.set_file(path)
        return path

    def run_and_wait(self, timeout: float = 120, mode: str | None = None) -> str:
        self.window.run(mode)
        self.assertTrue(wait_until(lambda: idle(self.window.tasks), timeout))
        return self.window.console.toPlainText()

    # ---- D
    def test_a_d_file_changes_the_language_and_its_options(self):
        w = self.window
        w.extra.setText("-DLOCAL")
        with mock.patch.dict(w._compilers, {"d": "/usr/bin/gdc"}):
            self.source("a.d", "void main() {}\n")
            self.assertEqual(w.lang.value(), "D")
            self.assertEqual((w.std.currentText(), w.std.isEnabled()), ("d2", False))
            self.assertEqual(w.extra.text(), "")              # GCC's flags are not D's
            w.extra.setText("-fversion=LOCAL")
            self.assertFalse(w.switch_rows["gnu"].box.isEnabled())
            self.assertFalse(w.switch_rows["ub_trap"].box.isEnabled())
            self.assertIn("gdc", w.preview_plain)
            self.assertIn("-fversion=LOCAL", w.preview_plain)
            self.assertNotIn("-std", w.preview_plain)
            self.source("b.c", "int main(void) { return 0; }\n")
            self.assertEqual((w.lang.value(), w.extra.text()), ("C", "-DLOCAL"))
            self.assertTrue(w.std.isEnabled() and w.switch_rows["gnu"].box.isEnabled())
            self.source("a.d", "void main() {}\n")
            self.assertEqual(w.extra.text(), "-fversion=LOCAL")
        w.extra.setText("")
        self.source("b.c", "int main(void) { return 0; }\n")
        w.extra.setText("")

    def test_a_missing_d_compiler_is_named(self):
        w = self.window
        with mock.patch.dict(w._compilers, {"d": None}), mock.patch.object(system, "find_tool", lambda n: None), \
                mock.patch.dict(w.compilers, {"d": toolchain.CompilerInfo(None, None, False)}):
            self.source("a.d", "void main() {}\n")
            self.assertIn("D language pack", w.compiler_pill.text())
            self.assertIn("D language pack", self.run_and_wait())

    def test_a_mode_the_compiler_lacks_says_so(self):
        with mock.patch.dict(self.window._compilers, {"d": "/opt/dmd"}):
            self.source("a.d", "void main() {}\n")
            self.assertIn("Install GDC", self.run_and_wait(mode="vec"))

    @unittest.skipUnless(toolchain.find_compiler("d"), "no D compiler")
    def test_builds_and_runs_d(self):
        self.source("sum.d", 'import std.stdio;\nvoid main() {\n    int a, b;\n    readf(" %d %d", &a, &b);\n'
                             '    writeln("sum=", a + b);\n}\n')
        self.window.stdin_box.setPlainText("4 38")
        out = self.run_and_wait()
        self.assertIn("sum=42", out)
        self.assertIn("exit code 0", out)

    @unittest.skipUnless(toolchain.find_compiler("d"), "no D compiler")
    def test_d_errors_are_underlined(self):
        self.source("bad.d", "void main() {\n    int x = 3.5;\n}\n")
        out = self.run_and_wait()
        self.assertIn("bad.d:2:", out)
        self.assertIn("hint:", out)
        self.assertEqual([(d.line, d.severity) for d in self.window.editor_panel.editor.diagnostics], [(2, "error")])

    def test_d_colouring(self):
        """/+ comments +/ nest, and `raw strings` have no escapes."""
        self.source("c.d", "/+ a /+ b +/\nint c; +/ int d;\nauto s = `x\\`; int e;\n")
        document = self.window.editor_panel.editor.document()

        def colours(line: int, word: str) -> str:
            block = document.findBlockByNumber(line)
            at = block.text().index(word)
            return next((f.format.foreground().color().name() for f in block.layout().formats()
                         if f.start <= at < f.start + f.length), "")
        comment, keyword = colours(0, "b +/"), colours(1, "int d")
        self.assertEqual(colours(1, "int c"), comment)
        self.assertNotEqual(comment, keyword)
        self.assertEqual(colours(2, "int e"), keyword)
        self.assertNotIn(colours(2, "x"), ("", keyword, comment))

    def open_and_wait(self, folder: Path) -> None:
        self.window.open_folder(folder)
        self.assertTrue(wait_until(lambda: not self.window.explorer.scanning, 20))

    def test_builds_and_runs_with_stdin(self):
        self.source("sum.c", '#include <stdio.h>\nint main(void){int a,b;scanf("%d %d",&a,&b);'
                             'printf("sum=%d\\n",a+b);return 0;}\n')
        self.window.stdin_box.setPlainText("4 38")
        out = self.run_and_wait()
        self.assertIn("sum=42", out)
        self.assertIn("exit code 0", out)

    def test_changing_an_option_rebuilds(self):
        self.source("hi.cpp", '#include <cstdio>\nint main(){std::puts("hi");}\n')
        self.assertIn("Built", self.run_and_wait())
        self.assertNotIn("Built", self.run_and_wait())           # nothing changed: no rebuild
        self.window.opt.set_value("-O2")
        out = self.run_and_wait()
        self.assertIn("Rebuilding: build options changed", out)
        self.assertIn("-O2", toolchain.stamp_path(toolchain.output_path(self.dir / "hi.cpp")).read_text())

    def test_changing_a_header_rebuilds(self):
        (self.dir / "v.h").write_text("#define V 1\n")
        self.source("v.c", '#include <stdio.h>\n#include "v.h"\nint main(void){printf("v=%d\\n",V);return 0;}\n')
        self.assertIn("v=1", self.run_and_wait())
        (self.dir / "v.h").write_text("#define V 2\n")
        t = time.time() + 10
        os.utime(self.dir / "v.h", (t, t))
        out = self.run_and_wait()
        self.assertIn("v.h changed", out)
        self.assertIn("v=2", out)

    def test_program_flooding_output_does_not_freeze_the_window(self):
        self.source("spam.c", '#include <stdio.h>\nint main(void){for(int i=0;i<300000;i++)'
                              'printf("spam line %d\\n",i);puts("THE END");return 0;}\n')
        self.window.build()
        self.assertTrue(wait_until(lambda: idle(self.window.tasks), 120))
        meter = StallMeter()
        meter.start()
        out = self.run_and_wait()
        meter.stop()
        self.assertIn("THE END", out)
        self.assertLess(meter.worst, MAX_STALL, f"UI thread stalled for {meter.worst:.2f} s")

    def test_stop_ends_a_program_that_never_finishes(self):
        self.source("loop.c", "#include <stdio.h>\nint main(void){puts(\"started\");fflush(stdout);"
                              "for(;;){}return 0;}\n")
        self.window.run()
        self.assertTrue(wait_until(lambda: "started" in self.window.console.toPlainText(), 60))
        self.assertTrue(self.window.b_stop.isEnabled())
        self.window.stop()
        self.assertTrue(wait_until(lambda: idle(self.window.tasks), 20))
        self.assertIn("Stopped by you.", self.window.console.toPlainText())
        self.assertFalse(self.window.b_stop.isEnabled())

    def test_relative_path_still_builds(self):
        (self.dir / "rel.c").write_text('#include <stdio.h>\nint main(void){puts("relative ok");return 0;}\n')
        old = os.getcwd()
        os.chdir(self.dir.parent)
        try:
            self.window.set_file(Path(self.dir.name) / "rel.c")
        finally:
            os.chdir(old)
        self.assertTrue(self.window.file.is_absolute())
        self.assertIn("relative ok", self.run_and_wait())

    def test_open_folder_shows_the_tree_and_picks_a_runnable_file(self):
        (self.dir / "lib").mkdir()
        (self.dir / "lib" / "util.c").write_text("int twice(int x) { return 2 * x; }\n")
        (self.dir / "lib" / "util.h").write_text("int twice(int x);\n")
        (self.dir / "prog.c").write_text('#include <stdio.h>\nint main(void){puts("from the folder");return 0;}\n')
        self.open_and_wait(self.dir)
        explorer = self.window.explorer
        self.assertTrue(explorer.tree.isVisibleTo(self.window))
        shown = {Path(p).name for p in explorer._items}
        self.assertEqual(shown, {"lib", "util.c", "util.h", "prog.c"})
        self.assertEqual(self.window.file, (self.dir / "prog.c").resolve())     # the one with main()
        self.assertIn("1 can run", explorer.summary.text())
        self.assertIn("from the folder", self.run_and_wait())

    def test_choosing_a_file_in_the_tree_selects_it(self):
        (self.dir / "a.c").write_text("int main(void){return 0;}\n")
        (self.dir / "b.cpp").write_text("int main(){}\n")
        (self.dir / "b.hpp").write_text("#pragma once\n")
        self.open_and_wait(self.dir)
        tree = self.window.explorer.tree
        item = self.window.explorer._items[str((self.dir / "b.cpp").resolve())]
        tree.setCurrentItem(item)
        self.assertEqual(self.window.file.name, "b.cpp")
        self.assertEqual(self.window.lang.value(), "C++")
        header = self.window.explorer._items[str((self.dir / "b.hpp").resolve())]
        tree.setCurrentItem(header)                     # a header cannot be built on its own
        self.assertEqual(self.window.file.name, "b.cpp")

    def test_explorer_follows_the_disk(self):
        self.open_and_wait(self.dir)
        self.assertEqual(self.window.explorer._items, {})
        (self.dir / "new.c").write_text("int main(void){return 0;}\n")
        self.assertTrue(wait_until(lambda: str((self.dir / "new.c").resolve()) in self.window.explorer._items, 10)
                        or self.window.explorer.refresh() or
                        str((self.dir / "new.c").resolve()) in self.window.explorer._items)
        self.window.explorer.close_folder()
        self.assertFalse(self.window.explorer.tree.isVisibleTo(self.window))
        self.assertIsNone(self.window.explorer.folder)

    def test_preview_follows_the_options(self):
        self.source("p.cpp", "int main(){}\n")
        self.window.checks["werror"].setChecked(True)
        self.window.extra.setText("-DLOCAL")
        preview = self.window.preview_plain
        self.assertIn("-Werror", preview)
        self.assertIn("-DLOCAL", preview)
        self.assertIn("p.cpp", preview)
        self.assertIn("-Werror", self.window.preview.text().replace("\u2060", ""))      # the coloured label shows the same

    def test_command_tokens_are_relative(self):
        import launcher_app
        folder = Path("/work/course/ex01").resolve()
        cmd = [str(Path("/opt/gcc/bin/g++")), "-std=c++20", f"-I{folder.parent / 'common'}",
               str(folder / "a.cpp"), "-o", str(folder / "build" / "a")]
        tokens = launcher_app.command_tokens(cmd, folder)
        self.assertEqual(tokens[0], ("compiler", "g++"))
        self.assertIn(("include", "-I../common"), tokens)
        self.assertIn(("file", "a.cpp"), tokens)
        self.assertIn(("file", "build/a"), tokens)
        self.assertIn("-I../common", launcher_app.command_html(tokens).replace("\u2060", ""))

    def test_more_options_fold(self):
        more = self.window.more
        was = more.expanded
        more.set_expanded(not was)
        self.assertEqual(more.body.isHidden(), was)
        more.set_expanded(was)


    # ------------------------------------------------------------ 1.4.0
    def test_scanning_a_big_folder_does_not_freeze_the_window(self):
        for d in range(40):
            sub = self.dir / f"d{d:02}"
            sub.mkdir()
            for f in range(60):
                (sub / f"f{f:02}.c").write_text("/* filler */\n" * 400 + "int main(void){return 0;}\n")
        meter = StallMeter()
        meter.start()
        self.open_and_wait(self.dir)
        meter.stop()
        self.assertEqual(len([p for p in self.window.explorer._items if p.endswith(".c")]), 2400)
        self.assertLess(meter.worst, MAX_STALL, f"UI thread stalled for {meter.worst:.2f} s")

    def test_wheel_does_not_change_an_unfocused_combo_box(self):
        from PySide6.QtCore import QPoint, QPointF
        from PySide6.QtGui import QWheelEvent
        combo = self.window.std
        before = combo.currentIndex()
        ev = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(0, 0), QPoint(0, -120),
                         Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                         Qt.ScrollPhase.NoScrollPhase, False)
        QApplication.sendEvent(combo, ev)
        self.assertEqual(combo.currentIndex(), before)

    def set_mode(self, key: str) -> None:
        box = self.window.mode_box
        box.setCurrentIndex(box.findData(key))

    def test_run_button_and_fields_follow_the_mode(self):
        self.set_mode("check")
        self.assertIn("Check", self.window.b_run.text())
        self.assertTrue(self.window.expected_box.isVisibleTo(self.window))
        self.set_mode("bench")
        self.assertFalse(self.window.expected_box.isVisibleTo(self.window))
        self.assertFalse(self.window.runs_row.isHidden())
        self.assertTrue(self.window.limit_row.isHidden())
        self.set_mode("here")
        self.assertTrue(self.window.runs_row.isHidden())
        self.assertFalse(self.window.limit_row.isHidden())

    def test_standalone_executable_goes_to_dist(self):
        self.source("tool.c", '#include <stdio.h>\nint main(void){puts("standalone");return 0;}\n')
        self.set_mode("exe")
        self.assertIn("-O2", self.window.preview_plain)
        self.assertNotIn(" -g ", self.window.preview_plain)
        out = self.run_and_wait()
        exe = toolchain.standalone_path(self.dir / "tool.c")
        self.assertTrue(exe.is_file(), out)
        self.assertIn("Standalone executable", out)
        self.assertFalse(self.window.b_show.isHidden())
        if not system.IS_MAC:
            import subprocess
            # No PATH at all, so a missing DLL would show. Windows refuses a completely empty
            # environment (WinError 87): it needs SystemRoot, which is not a program folder.
            bare = {"SystemRoot": os.environ["SystemRoot"]} if system.IS_WINDOWS else {}
            self.assertIn("standalone", subprocess.run([str(exe)], capture_output=True, text=True,
                                                       env=bare).stdout)

    def test_check_mode_accepts_and_rejects(self):
        self.source("twice.c", '#include <stdio.h>\nint main(void){int n;scanf("%d",&n);'
                               'printf("%d\\n",2*n);return 0;}\n')
        self.set_mode("check")
        self.window.stdin_box.setPlainText("21")
        self.window.expected_box.setPlainText("42\n\n")
        self.assertIn("Accepted", self.run_and_wait())
        self.window.expected_box.setPlainText("43")
        out = self.run_and_wait()
        self.assertIn("wrong answer", out)
        self.assertIn("line 1 differs", out)

    # Every return value checked: glibc marks freopen and scanf warn_unused_result, which fails the
    # build on Linux at -O2 when an earlier test left "Treat warnings as errors" on.
    TEST_CASES = ('#include <stdio.h>\nint main(void){int t;if(scanf("%d",&t)!=1)return 1;'
                  'while(t--){int n;long long s=0,x;if(scanf("%d",&n)!=1)return 1;'
                  'for(int i=0;i<n;i++){if(scanf("%lld",&x)!=1)return 1;s+=x;}'
                  'printf("%lld\\n",s);}return 0;}\n')
    PASTED = "5\r\n3\r\n8\u00a010 5\r\n\r\n6\r\n4 6 4 4 6 4\r\n3\r\n0 1 0\r\n2\r\n1 2\r\n3\r\n10 9 9"

    def test_pasted_test_cases_are_read(self):
        """1.8.0: a sample pasted from a web page (non-breaking space, blank line, no final newline)."""
        self.source("cases.c", self.TEST_CASES)
        self.window.stdin_box.setPlainText(self.PASTED)
        self.assertIn("11 lines, 23 values", self.window.stdin_label.text())   # the blank line is not counted
        self.assertGreater(self.window.stdin_box.height(), 80)          # the box grew to show it
        out = self.run_and_wait()
        self.assertIn("23\n28\n1\n3\n28", out)
        self.set_mode("check")
        self.window.expected_box.setPlainText("23 28 1 3 28")
        self.assertIn("Accepted", self.run_and_wait())
        self.window.expected_box.setPlainText("23\n28\n2\n3\n28")
        out = self.run_and_wait()
        self.assertIn("Wrong answer".lower(), out.lower())
        self.assertIn("line 3", out)

    def test_usaco_file_io_uses_the_input_box(self):
        """1.8.0: freopen("paint.in"): the Input box is written to paint.in, paint.out is shown."""
        code = self.TEST_CASES.replace("int main(void){", 'int main(void){if(!freopen("paint.in","r",stdin))'
                                       'return 9;if(!freopen("paint.out","w",stdout))return 8;')
        self.source("paint.c", code)
        self.assertIn("written to paint.in", self.window.stdin_label.text())
        out = self.run_and_wait()                       # nothing to read: not run, and it says why
        self.assertIn("reads its input from paint.in", out)
        self.window.stdin_box.setPlainText(self.PASTED)
        out = self.run_and_wait()
        self.assertIn("── paint.out", out)
        self.assertIn("23\n28\n1\n3\n28", out)
        (self.dir / "paint.out").write_text("23\n28\n1\n3\n28\n")
        self.set_mode("check")
        self.window.stdin_box.setPlainText("")
        (self.dir / "paint.in").write_text(self.PASTED)
        self.assertIn("Accepted", self.run_and_wait())
        self.set_mode("tests")
        self.assertIn("All 1 tests passed", self.run_and_wait())
        self.assertEqual((self.dir / "paint.out").read_text(), "23\n28\n1\n3\n28\n")

    def test_check_mode_reads_sample_files(self):
        self.source("echo.c", '#include <stdio.h>\nint main(void){int n;scanf("%d",&n);'
                              'printf("%d\\n",n+1);return 0;}\n')
        (self.dir / "echo.in").write_text("6\n")
        (self.dir / "echo.out").write_text("7\n")
        self.set_mode("check")
        out = self.run_and_wait()
        self.assertIn("Input from echo.in", out)
        self.assertIn("Accepted", out)

    def test_benchmark_times_every_run(self):
        self.source("fast.c", "int main(void){return 0;}\n")
        self.set_mode("bench")
        self.window.runs_box.setValue(3)
        out = self.run_and_wait()
        self.assertIn("run   3", out)
        self.assertIn("3 runs: fastest", out)

    def test_mode_is_remembered(self):
        self.set_mode("bench")
        self.window._save()
        self.assertEqual(self.window.settings.get("run_mode"), "bench")

    # ------------------------------------------------------------ 1.5.0
    def test_failed_build_explains_the_error(self):
        self.source("bad.cpp", "#include <iostream>\nint main() {\n    cout << 1\n    return 0;\n}\n")
        out = self.run_and_wait()
        self.assertIn("build failed", out)
        self.assertIn("hint:", out)
        self.assertIn("std::cout", out)

    def test_hints_can_be_turned_off(self):
        self.window.checks["hints"].setChecked(False)
        try:
            self.source("bad2.c", "int main(void) { return x; }\n")
            out = self.run_and_wait()
            self.assertIn("build failed", out)
            self.assertNotIn("hint:", out)
        finally:
            self.window.checks["hints"].setChecked(True)

    def test_new_file_from_template_is_selected_and_runs(self):
        from devkit import templates
        self.open_and_wait(self.dir)
        src = templates.create(self.dir, "hello", "c_hello")[0]
        self.window.set_file(src)
        self.window.stdin_box.setPlainText("2 40")
        out = self.run_and_wait()
        self.assertIn("2 + 40 = 42", out)

    def test_palette_finds_files_and_actions(self):
        from devkit import qt as ui
        (self.dir / "alpha.c").write_text("int main(void){return 0;}\n")
        (self.dir / "beta.cpp").write_text("int main(){}\n")
        self.open_and_wait(self.dir)
        items = self.window._palette_items()
        titles = [i["title"] for i in items]
        self.assertIn("alpha.c", titles)
        self.assertIn("beta.cpp", titles)
        self.assertTrue(any(t.startswith("Standard: ") for t in titles))
        pal = ui.CommandPalette(self.window, items)
        pal.field.setText("bet")
        self.assertTrue(pal.list.item(0).text().startswith("beta.cpp"))
        pal.dialog.close()

    def test_appearance_switch_keeps_the_output(self):
        from devkit import qt as ui
        self.window.console.write("error: kept across themes")
        for look in ("light", "dark", "system"):
            ui.apply_theme(appearance=look)
            self.assertIn("kept across themes", self.window.console.toPlainText())
        ui.apply_theme(appearance="dark", accent="green")
        self.assertEqual(ui.ACCENT, ui.ACCENTS["green"][0])
        ui.apply_theme(accent="blue")

    # ------------------------------------------------------------ 1.5.0 (editor)
    def test_editor_shows_the_chosen_file(self):
        src = self.source("show.c", "int main(void) {\n    return 0;\n}\n")
        panel = self.window.editor_panel
        self.assertEqual(panel.path, src.resolve())
        self.assertIn("return 0;", panel.editor.toPlainText())
        self.assertFalse(panel.dirty)
        self.assertFalse(panel.editor.isReadOnly())

    def test_f5_saves_the_editor_before_building(self):
        self.source("edit.cpp", '#include <cstdio>\nint main(){std::puts("old");}\n')
        ed = self.window.editor_panel.editor
        replace_text(ed, ed.toPlainText().replace("old", "new"))
        self.assertTrue(self.window.editor_panel.dirty)
        out = self.run_and_wait()
        self.assertIn("new", out)
        self.assertFalse(self.window.editor_panel.dirty)
        self.assertIn('"new"', (self.dir / "edit.cpp").read_text())

    def test_failed_build_underlines_the_line_and_double_click_goes_there(self):
        self.source("err.cpp", "int main() {\n    int a = 1;\n    return b;\n}\n")
        self.run_and_wait()
        ed = self.window.editor_panel.editor
        self.assertTrue(wait_until(lambda: bool(ed.diagnostics), 5))
        marks = {d.line: d.severity for d in ed.diagnostics}
        self.assertEqual(marks.get(3), "error")
        self.assertEqual(marks.get(2), "warning")          # unused variable a
        ed.go_to(1)
        self.assertTrue(self.window._open_location("err.cpp", 3, 12))
        self.assertEqual(ed.textCursor().blockNumber(), 2)
        self.assertEqual(ed.textCursor().positionInBlock(), 11)
        ed.insertPlainText("x")                            # editing clears the old marks
        self.assertEqual(ed.diagnostics, [])

    def test_editor_follows_a_change_made_elsewhere(self):
        src = self.source("outside.c", "int main(void) { return 0; }\n")
        time.sleep(0.05)
        src.write_text("int main(void) { return 7; }\n")
        panel = self.window.editor_panel
        self.assertTrue(wait_until(lambda: "return 7" in panel.editor.toPlainText(), 5))
        self.assertFalse(panel.dirty)

    def test_unsaved_changes_ask_before_switching(self):
        from PySide6.QtWidgets import QMessageBox
        self.source("one.c", "int main(void) { return 1; }\n")
        panel = self.window.editor_panel
        replace_text(panel.editor, "int main(void) { return 11; }\n")
        other = self.dir / "two.c"
        other.write_text("int main(void) { return 2; }\n")

        def press(label):
            def fake_exec(box):
                for b in box.buttons():
                    if b.text() == label:
                        box._clicked = b
                return 0
            return fake_exec
        with mock.patch.object(QMessageBox, "exec", press("Cancel")), \
                mock.patch.object(QMessageBox, "clickedButton", lambda box: box._clicked):
            self.assertFalse(self.window.set_file(other))
        self.assertEqual(panel.path.name, "one.c")
        with mock.patch.object(QMessageBox, "exec", press("Save")), \
                mock.patch.object(QMessageBox, "clickedButton", lambda box: box._clicked):
            self.assertTrue(self.window.set_file(other))
        self.assertIn("return 11", (self.dir / "one.c").read_text())
        self.assertEqual(panel.path.name, "two.c")

    def test_typing_indents_and_closes_brackets(self):
        from PySide6.QtTest import QTest
        self.source("type.c", "")
        ed = self.window.editor_panel.editor
        ed.setFocus()
        QTest.keyClicks(ed, "int main(void) {")
        QTest.keyClick(ed, Qt.Key.Key_Return)
        QTest.keyClicks(ed, "return 0;")
        text = ed.toPlainText()
        self.assertIn("int main(void) {\n    return 0;\n}", text)    # } added, body indented
        ed.selectAll()
        ed.toggle_comment()
        self.assertTrue(all(ln.startswith("// ") or not ln for ln in ed.toPlainText().splitlines()))

    def test_run_on_save_runs_again(self):
        self.source("again.c", '#include <stdio.h>\nint main(void){puts("v1");return 0;}\n')
        self.window.checks["run_on_save"].setChecked(True)
        try:
            ed = self.window.editor_panel.editor
            replace_text(ed, ed.toPlainText().replace("v1", "v2"))
            self.window.save_file()
            ok = wait_until(lambda: "v2" in self.window.console.toPlainText()
                            and idle(self.window.tasks), 60)
            self.assertTrue(ok, f"dirty={self.window.editor_panel.dirty} busy={self.window.tasks.busy}\n"
                                f"disk={(self.dir / 'again.c').read_text()!r}\n"
                                f"console={self.window.console.toPlainText()!r}")
        finally:
            self.window.checks["run_on_save"].setChecked(False)

    @unittest.skipUnless(HAS_GCC, "GCC not installed")
    def test_assembly_mode_shows_source_lines(self):
        self.source("asm.c", "int sq(int x) {\n    return x * x;\n}\nint main(void) { return sq(3) - 9; }\n")
        self.window.opt.set_value("-O2")
        try:
            out = self.run_and_wait(mode="asm")
        finally:
            self.window.opt.set_value("-O0")
        self.assertIn("; 2: return x * x;", out)
        self.assertIn("instructions at -O2", out)
        self.assertNotIn(".cfi", out)

    @unittest.skipUnless(HAS_GCC, "GCC not installed")
    def test_vectorisation_report_names_the_loops(self):
        self.source("vec.cpp", "void axpy(float* __restrict__ y, const float* __restrict__ x, float a, int n) {\n"
                               "    for (int i = 0; i < n; ++i) y[i] += a * x[i];\n}\n"
                               # A printf call in the body is never vectorised, by any GCC version. (An early-exit search
                               # loop is: GCC 14 and newer vectorise those, so the test must not use one.)
                               "void show(const int* a, int n) {\n"
                               "    for (int i = 0; i < n; ++i) __builtin_printf(\"%d\\n\", a[i]);\n}\n"
                               "int main() { return 0; }\n")
        out = self.run_and_wait(mode="vec")
        self.assertIn("vec.cpp:2: ✓ vectorised", out)
        self.assertIn("vec.cpp:5: ✗ not vectorised", out)
        self.assertIn("1 of 2 loops vectorised", out)


    # ------------------------------------------------------ 1.5.0 (judge)
    JUDGE = ('#include <stdio.h>\nint main(void){int n;if(scanf("%d",&n)!=1)return 2;'
             'if(n<0){for(;;){}}if(n==0)return 3;printf("%d\\n",2*n);return 0;}\n')

    @unittest.skipUnless(HAS_GCC, "GCC not installed")
    def test_test_all_gives_each_sample_a_verdict(self):
        self.source("judge.c", self.JUDGE)
        for name, text in (("judge.in", "21"), ("judge.out", "42"), ("judge.2.in", "5"), ("judge.2.out", "11"),
                           ("judge.3.in", "-1"), ("judge.3.out", "0"), ("judge.4.in", "0"), ("judge.4.out", "0"),
                           ("tests/1.in", "4"), ("tests/1.out", "8")):
            (self.dir / name).parent.mkdir(exist_ok=True)
            (self.dir / name).write_text(text + "\n")
        self.set_mode("tests")
        self.window.limit_box.setValue(1)
        try:
            out = self.run_and_wait()
        finally:
            self.window.limit_box.setValue(0)
        self.assertIn("on 5 samples", out)
        self.assertRegex(out, r"✓  1  sample\s+Accepted")
        self.assertRegex(out, r"✗  2  2\s+Wrong answer")
        self.assertIn("line 1 differs: expected '11', got '10'", out)
        self.assertRegex(out, r"✗  3  3\s+Time limit exceeded")
        self.assertRegex(out, r"✗  4  4\s+Runtime error")
        self.assertRegex(out, r"✓  5  tests/1\s+Accepted")
        self.assertIn("2 of 5 tests passed", out)
        self.assertIn("2 of 5", self.window.status_label.text())

    @unittest.skipUnless(HAS_GCC, "GCC not installed")
    def test_test_all_without_samples_says_how_to_add_them(self):
        self.source("lonely.c", "int main(void){return 0;}\n")
        self.set_mode("tests")
        out = self.run_and_wait()
        self.assertIn("no samples found", out)
        self.assertIn("lonely.2.in", out)

    @unittest.skipUnless(HAS_GCC, "GCC not installed")
    def test_time_limit_stops_an_endless_loop(self):
        self.source("loop.c", "int main(void){for(;;){}}\n")
        self.window.limit_box.setValue(1)
        try:
            start = time.perf_counter()
            out = self.run_and_wait(timeout=60)
        finally:
            self.window.limit_box.setValue(0)
        self.assertIn("time limit exceeded: stopped after 1 s", out)
        self.assertIn("hint: The program was still running", out)
        self.assertLess(time.perf_counter() - start, 30)

    @unittest.skipUnless(HAS_GCC and sys.platform != "win32", "GCC not installed")
    def test_finished_run_shows_peak_memory(self):
        self.source("mem.c", "#include <stdlib.h>\n#include <string.h>\n#include <stdio.h>\n"
                             "int main(void){int n=40000000;char*p=malloc(n);memset(p,1,n);long s=0;"
                             "for(int i=0;i<n;i+=4096)s+=p[i];printf(\"%ld\\n\",s);free(p);return 0;}\n")
        out = self.run_and_wait()
        self.assertRegex(out, r"peak memory (3\d|4\d)\.\d MB")

    def _asan_works(self) -> bool:
        if not toolchain.sanitizers_supported():
            return False
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "a.c"
            src.write_text("int main(void){return 0;}\n")
            return subprocess.run(["gcc", "-fsanitize=address,undefined", str(src), "-o", str(Path(d) / "a")],
                                  capture_output=True).returncode == 0

    @unittest.skipUnless(HAS_GCC, "GCC not installed")
    def test_memory_checks_report_an_out_of_bounds_write(self):
        if not self._asan_works():
            self.skipTest("this GCC has no AddressSanitizer runtime")
        self.source("oob.cpp", "#include <vector>\nint main(){std::vector<int> v(4);\nint* p = v.data();\n"
                               "p[4] = 1;\nreturn 0;}\n")
        self.window.checks["sanitize"].setChecked(True)
        try:
            self.assertIn("-fsanitize=address,undefined", self.window.preview_plain)
            out = self.run_and_wait()
        finally:
            self.window.checks["sanitize"].setChecked(False)
        self.assertIn("heap-buffer-overflow", out)
        self.assertIn("oob.cpp:4", out)
        self.assertIn("hint: Out of bounds on the heap", out)

    @unittest.skipUnless(HAS_GCC, "GCC not installed")
    def test_compare_mode_times_each_level(self):
        self.source("work.c", "#include <stdio.h>\nint main(void){volatile long s=0;for(long i=0;i<3000000;i++)s+=i%7;"
                              "printf(\"%ld\\n\",(long)s);return 0;}\n")
        self.set_mode("compare")
        self.window.runs_box.setValue(2)
        out = self.run_and_wait(timeout=180)
        self.assertIn("speed-up", out)
        for level in ("-O0", "-O2", "-O3"):
            self.assertIn(f"── {level}", out)
            self.assertTrue(toolchain.compare_path(self.dir / "work.c", level).exists())
        self.assertIn("✓ Fastest:", out)

    def test_find_and_replace(self):
        self.source("names.c", "int foo = 1;\nint food = foo + foo;\n")
        panel = self.window.editor_panel
        panel.show_replace()
        self.assertTrue(panel.replace_row.isVisibleTo(self.window))
        panel.find_field.setText("foo")
        self.assertEqual(panel.find_count.text(), "4 found")
        panel.b_word.setChecked(True)
        self.assertEqual(panel.find_count.text(), "3 found")             # not "food"
        panel.replace_field.setText("bar")
        self.assertEqual(panel.replace_all(), 3)
        self.assertEqual(panel.editor.toPlainText(), "int bar = 1;\nint food = bar + bar;\n")
        panel.editor.undo()                                              # one step undoes all of it
        self.assertEqual(panel.editor.toPlainText(), "int foo = 1;\nint food = foo + foo;\n")
        self.assertTrue(panel.replace_one())
        self.assertEqual(panel.editor.toPlainText().count("bar"), 1)
        panel.b_word.setChecked(False)
        panel.hide_find()

    def test_autocomplete_suggests_and_tab_accepts(self):
        from PySide6.QtTest import QTest
        self.source("auto.cpp", "#include <vector>\nint counter_value = 0;\n")
        ed = self.window.editor_panel.editor
        ed.setFocus()
        cur = ed.textCursor()
        cur.movePosition(cur.MoveOperation.End)
        ed.setTextCursor(cur)
        QTest.keyClicks(ed, "int x = coun")
        self.assertTrue(ed.completer().popup().isVisible())
        self.assertIn("counter_value", [ed.completer().completionModel().index(i, 0).data()
                                        for i in range(ed.completer().completionCount())])
        QTest.keyClick(ed, Qt.Key.Key_Tab)
        self.assertTrue(ed.toPlainText().endswith("int x = counter_value"))
        self.assertFalse(ed.completer().popup().isVisible())
        QTest.keyClicks(ed, "; // coun")                                # not inside a comment
        self.assertFalse(ed.completer().popup().isVisible())
        self.window.checks["autocomplete"].setChecked(False)
        try:
            QTest.keyClick(ed, Qt.Key.Key_Return)
            QTest.keyClicks(ed, "coun")
            self.assertFalse(ed.completer().popup().isVisible())
            QTest.keyClick(ed, Qt.Key.Key_Space, Qt.KeyboardModifier.ControlModifier)
            self.assertTrue(ed.completer().popup().isVisible())         # Ctrl+Space still asks
            QTest.keyClick(ed, Qt.Key.Key_Escape)
        finally:
            self.window.checks["autocomplete"].setChecked(True)

    def test_status_line_follows_the_cursor(self):
        self.source("pos.c", "int a;\nint bb;\n")
        panel = self.window.editor_panel
        panel.editor.go_to(2, 3)
        self.assertIn("Ln 2, Col 3", panel.status_line.text())
        self.assertIn("LF", panel.status_line.text())
        self.assertIn("C", panel.status_line.text())

    def test_switch_rows_toggle_and_build_hud(self):
        from PySide6.QtTest import QTest
        self.window.more.set_expanded(True)          # werror lives under More options
        row = self.window.switch_rows["werror"]
        before = row.box.isChecked()
        QTest.mouseClick(row.label, Qt.MouseButton.LeftButton)
        self.assertNotEqual(row.box.isChecked(), before)
        row.box.setChecked(before)
        mem = self.window.switch_rows["sanitize"]
        self.assertEqual(mem.box.isEnabled(), toolchain.sanitizers_supported())
        if HAS_GCC:
            self.source("ok.c", "int main(void){return 0;}\n")
            self.window.build()
            self.assertTrue(wait_until(lambda: idle(self.window.tasks), 60))
            self.assertTrue(self.window.hud.isVisible())
            self.assertIn("Build Succeeded", self.window.hud.text.text())
            self.assertEqual(self.window.activity.file.text(), "ok.c")

    def test_parameter_hints_follow_the_call(self):
        from PySide6.QtTest import QTest
        self.source("hints.c", "#include <stdio.h>\nint area(int width, int height) { return width * height; }\n"
                               "int main(void) {\n    \n}\n")
        ed = self.window.editor_panel.editor
        hint = ed.sig_help
        ed.setFocus()
        ed.go_to(4, 5)
        QTest.keyClicks(ed, 'printf("%d", ')
        self.assertTrue(hint.isVisible())
        self.assertEqual(hint.signature.name, "printf")
        self.assertEqual(hint.active, 1)                                 # the "..." of printf
        line = ed.cursorRect().translated(ed.viewport().pos())
        self.assertTrue(hint.geometry().bottom() < line.top() or hint.geometry().top() > line.bottom())  # never on it
        QTest.keyClicks(ed, "area(3")
        self.assertEqual((hint.signature.name, hint.active), ("area", 0))
        self.assertIn("line 2", hint.doc.text())
        QTest.keyClicks(ed, ", ")
        self.assertEqual(hint.active, 1)
        QTest.keyClicks(ed, "4))")
        self.assertFalse(hint.isVisible())
        QTest.keyClicks(ed, ";")
        self.window.checks["param_hints"].setChecked(False)
        try:
            QTest.keyClick(ed, Qt.Key.Key_Return)
            QTest.keyClicks(ed, "area(")
            self.assertFalse(hint.isVisible())
            QTest.keyClick(ed, Qt.Key.Key_Space, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
            self.assertTrue(hint.isVisible())                            # Ctrl+Shift+Space still asks
            QTest.keyClick(ed, Qt.Key.Key_Escape)
            self.assertFalse(hint.isVisible())
        finally:
            self.window.checks["param_hints"].setChecked(True)

    def test_go_to_function_lists_the_files_functions(self):
        self.source("funcs.cpp", "int helper(int x) {\n    return x;\n}\n\ndouble mean(const int *a, int n) {\n"
                                 "    return 0;\n}\nint main() { return helper(1); }\n")
        items = self.window._function_items()
        self.assertEqual([i["title"] for i in items], ["helper(int x)", "mean(const int *a, int n)", "main()"])
        items[1]["run"]()
        self.assertEqual(self.window.editor_panel.editor.textCursor().blockNumber() + 1, 5)

    def test_move_lines_and_word_marks(self):
        from PySide6.QtTest import QTest
        self.source("lines.c", "int a = 1;\nint b = a + a;\nint c;\n")
        ed = self.window.editor_panel.editor
        ed.setFocus()
        ed.go_to(1, 5)
        self.assertTrue(wait_until(lambda: ed.marked_words() == 3, 2))  # a, a, a: every use of "a"
        QTest.keyClick(ed, Qt.Key.Key_Down, Qt.KeyboardModifier.AltModifier)
        self.assertEqual(ed.toPlainText(), "int b = a + a;\nint a = 1;\nint c;\n")
        QTest.keyClick(ed, Qt.Key.Key_Down, Qt.KeyboardModifier.AltModifier | Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(ed.toPlainText(), "int b = a + a;\nint a = 1;\nint a = 1;\nint c;\n")
        self.assertEqual(ed.textCursor().blockNumber(), 2)              # on the copy
        ed.undo()
        ed.undo()
        self.assertEqual(ed.toPlainText(), "int a = 1;\nint b = a + a;\nint c;\n")

    def test_output_timer_sleeps_when_idle(self):
        self.window.tasks.run("x", lambda: self.window.tasks.log("hello"))
        self.assertTrue(wait_until(lambda: idle(self.window.tasks), 10))
        wait_until(lambda: False, 0.2)
        self.assertFalse(self.window.tasks._timer.isActive())
        self.assertIn("hello", self.window.console.toPlainText())
        self.window.tasks.log("from the UI thread")                       # wakes it up again
        self.assertTrue(wait_until(lambda: "from the UI thread" in self.window.console.toPlainText(), 5))
        wait_until(lambda: False, 0.2)
        import threading
        threading.Thread(target=lambda: self.window.tasks.log("from a thread")).start()   # queued wake-up
        self.assertTrue(wait_until(lambda: "from a thread" in self.window.console.toPlainText(), 5))


    # ------------------------------------------------------------ mini card
    def test_mini_card_runs_c_and_cpp(self):
        self.source("m.c", '#include <stdio.h>\nint main(void){puts("card c");return 0;}\n')
        self.window.show_mini()
        self.assertTrue(self.window.mini.isVisible())
        self.assertFalse(self.window.isVisible())
        self.assertIs(self.window.console.window(), self.window.mini)
        self.assertIs(self.window.b_run.window(), self.window.mini)
        self.assertIn("card c", self.run_and_wait())
        self.source("m.cpp", '#include <cstdio>\nint main(){std::puts("card cpp");}\n')
        self.assertEqual(self.window.mini.b_file.text(), "m.cpp")
        self.assertEqual([p.name for p in self.window.mini.folder_sources()], ["m.c", "m.cpp"])
        self.assertIn("card cpp", self.run_and_wait())
        self.window.leave_mini()

    def test_leaving_the_mini_card_puts_everything_back(self):
        w = self.window
        moved = (w.activity, w.b_build, w.b_run, w.b_stop, w.std, w.mode_box, w.stdin_box, w.console,
                 w.switch_rows["run_on_save"])

        def places():
            return [(m.parentWidget(), m.parentWidget().layout().indexOf(m)) for m in moved]
        before = places()
        for _ in range(2):
            w.show_mini()
            w.leave_mini()
            self.assertEqual(places(), before)
        self.assertTrue(w.isVisible())
        self.assertFalse(w.mini.isVisible())
        self.assertTrue(w.stdin_box.isVisibleTo(w))
        self.assertTrue(w.activity.file.isVisibleTo(w))

    def test_mini_card_follows_a_save_made_elsewhere(self):
        src = self.source("w.c", '#include <stdio.h>\nint main(void){puts("first");return 0;}\n')
        self.window.checks["run_on_save"].setChecked(True)
        try:
            self.window.show_mini()
            time.sleep(0.05)
            src.write_text('#include <stdio.h>\nint main(void){puts("second");return 0;}\n')
            self.assertTrue(wait_until(lambda: "second" in self.window.console.toPlainText()
                                       and idle(self.window.tasks), 60))
        finally:
            self.window.checks["run_on_save"].setChecked(False)
            self.window.leave_mini()

    def test_closing_the_mini_card_remembers_it(self):
        self.window.show_mini()
        self.window.mini.close()
        self.assertTrue(self.window.settings.get("mini"))
        self.assertFalse(self.window.mini.isVisible())


@unittest.skipUnless(HAS_QT, "PySide6 not installed")
class ThemeTests(unittest.TestCase):
    def test_fuzzy_score_prefers_prefixes(self):
        from devkit import qt as ui
        self.assertGreater(ui.fuzzy_score("mand", "mandelbrot.cpp"), ui.fuzzy_score("mand", "make a standalone"))
        self.assertIsNone(ui.fuzzy_score("xyz", "main.c"))
        self.assertEqual(ui.fuzzy_score("", "anything"), 0)

    def test_switch_images_are_drawn(self):
        app()
        from devkit import qt as ui
        ui.apply_theme(appearance="light", accent="purple")
        folder = system.APP_DIR / "theme" / "light-purple"
        for name in ("switch_on.png", "switch_off.png", "updown.png", "check.png"):
            self.assertTrue((folder / name).exists(), name)
        ui.apply_theme(appearance="dark", accent="blue")


    def test_theme_switch_keeps_program_output_plain(self):
        app()
        from devkit import qt as ui
        console = ui.Console()
        console.write("error: from the compiler")
        console.write_raw("error from the program\n")
        ui.apply_theme(appearance="light")
        doc = console.document()
        first = doc.findBlockByNumber(0).begin().fragment().charFormat().foreground().color().name()
        second = doc.findBlockByNumber(1).begin().fragment().charFormat().foreground().color().name()
        self.assertEqual(first, QColor(ui.ERR).name())
        self.assertEqual(second, QColor(ui.TEXT).name())
        ui.apply_theme(appearance="dark")
        del console
        collect()


if __name__ == "__main__":
    unittest.main()
