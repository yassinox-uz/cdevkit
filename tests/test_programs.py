"""The programs in tests/programs, built and run the way the launcher and cdk do it.

    judge/          one problem, three solutions (.c, .cpp, .d), the same samples (.in, .out)
    c/ cpp/ d/      programs that check a part of their language and say "N checks passed"
    common/         check.h and check.d, the few lines those programs share

Every program must compile without a warning. They are copied to a temporary folder first, so
nothing is written here. Add a program by adding its file: it is found by its extension.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from devkit import buildplan, dlang, languages, system, toolchain  # noqa: E402

PROGRAMS = Path(__file__).resolve().parent / "programs"
# What needs a newer compiler than the oldest one tested (GCC 11, on Ubuntu 22.04).
STANDARDS = {"c": "c17", "cpp": "c++17", "d": "d2"}
CPP20 = {"ranges_concepts"}
OLDEST_GDC = 12                    # GDC 11 still speaks the D of 2018
TIME_LIMIT = 20.0                  # generous: a busy CI machine, an antivirus looking at a new .exe
WORKERS = max(2, min(8, (os.cpu_count() or 2) // 2))


def programs(language: str, folder: str) -> list[Path]:
    return sorted(p for p in (PROGRAMS / folder).iterdir() if languages.detect(p) == language)


def why_not(language: str) -> str | None:
    """Why this language's programs cannot be tested here, or None."""
    info = toolchain.compiler_info(language)
    if not info.path:
        return f"no {languages.LABELS[language]} compiler"
    if language == "d" and dlang.family(info.path) == dlang.GDC and toolchain.gcc_major(info.version) < OLDEST_GDC:
        return f"GDC {info.version} is too old"
    return None


def run(plan: buildplan.Plan, data: bytes = b"") -> toolchain.RunResult:
    """One run with its output captured, stopped at the time limit."""
    start = time.perf_counter()
    try:
        done = subprocess.run([str(plan.out)], input=data, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              cwd=plan.cwd, env=system.toolchain_env(), timeout=TIME_LIMIT)
    except subprocess.TimeoutExpired as exc:
        return toolchain.RunResult(None, (exc.stdout or b"").decode("utf-8", "replace"), TIME_LIMIT, timed_out=True)
    return toolchain.RunResult(done.returncode, done.stdout.decode("utf-8", "replace"), time.perf_counter() - start)


class LayoutTests(unittest.TestCase):
    """No compiler needed."""

    def test_every_problem_is_solved_in_every_language(self):
        solved = {key: {p.stem for p in programs(key, "judge")} for key in languages.LANGUAGES}
        self.assertGreaterEqual(len(solved["c"]), 20)
        for key in solved:
            self.assertEqual(solved[key], solved["c"], key)

    def test_every_problem_has_samples_with_answers(self):
        for src in programs("c", "judge"):
            samples = toolchain.find_samples(src)
            self.assertGreaterEqual(len(samples), 2, src.stem)
            for s in samples:
                self.assertTrue(s.input and s.expected, f"{src.stem} {s.name}")

    def test_no_stray_file(self):
        stems = {p.stem for p in programs("c", "judge")}
        for p in (PROGRAMS / "judge").iterdir():
            if p.is_file():
                self.assertIn(p.name.split(".")[0], stems, p.name)

    def test_the_launcher_sees_them_as_programs(self):
        from devkit import project
        for key in languages.LANGUAGES:
            for p in programs(key, "judge") + programs(key, key):
                self.assertTrue(project.has_main(p.read_text(encoding="utf-8"), key), p.name)
        self.assertFalse(project.has_main((PROGRAMS / "common" / "check.d").read_text(encoding="utf-8"), "d"))


class _Programs:
    """The tests of one language. `language` is set by the classes below."""
    language = ""

    @classmethod
    def setUpClass(cls):
        reason = why_not(cls.language)
        if reason:
            raise unittest.SkipTest(reason)
        info = toolchain.compiler_info(cls.language)
        cls.compiler, cls.major = info.path, toolchain.gcc_major(info.version)
        cls._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.root = Path(cls._tmp.name) / "programs"
        shutil.copytree(PROGRAMS, cls.root, ignore=shutil.ignore_patterns("build", "dist"))

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def build(self, src: Path, optimisation: str) -> buildplan.Plan:
        """Build `src` with every warning shown; one warning is a failure."""
        standard = "c++20" if src.stem in CPP20 else STANDARDS[self.language]
        opts = toolchain.BuildOptions(language=self.language, standard=standard, optimisation=optimisation,
                                      gcc_major=self.major)
        plan = buildplan.plan_for(src, "run", self.compiler, [src], opts)
        rc, said = buildplan.compile_plan(plan, lambda _line: None)
        if rc != 0 or any(re.search(r": (warning|error): ", line) for line in said):
            raise AssertionError(f"{src.name} {optimisation}: compiler exit {rc}\n" + "\n".join(said))
        return plan

    def judge(self, src: Path) -> list[str]:
        plan = self.build(src, "-O2")
        wrong = []
        for sample in toolchain.find_samples(src):
            result = run(plan, toolchain.clean_input_bytes(sample.input.read_bytes()))
            code, why = toolchain.verdict(result, sample.expected.read_text(encoding="utf-8"))
            if code != "AC":
                wrong.append(f"{src.name}, sample {sample.name}: {toolchain.VERDICT_TEXT[code]}: {why}\n"
                             + result.output[:600])
        return wrong

    def self_check(self, job: tuple[Path, str]) -> list[str]:
        src, level = job
        result = run(self.build(src, level))
        if result.rc == 0 and re.search(r"^\d+ checks passed\s*$", result.output, re.M):
            return []
        return [f"{src.name} {level}: exit {result.rc}\n{result.output[:1500]}"]

    def _all(self, work, jobs) -> None:
        """Run `work` on every job, several at a time, and report each failure on its own."""
        def guarded(job):
            try:
                return work(job)
            except AssertionError as exc:
                return [str(exc)]
        with ThreadPoolExecutor(WORKERS) as pool:
            for job, wrong in zip(jobs, pool.map(guarded, jobs)):
                with self.subTest(job[0].name if isinstance(job, tuple) else job.name):
                    self.assertFalse(wrong, "\n".join(wrong))

    def test_judge_problems(self):
        self._all(self.judge, [self.root / "judge" / p.name for p in programs(self.language, "judge")])

    def test_language_features_without_optimisation(self):
        self._features("-O0")

    def test_language_features_optimised(self):
        self._features("-O2")

    def _features(self, level: str) -> None:
        self._all(self.self_check, [(self.root / self.language / p.name, level)
                                    for p in programs(self.language, self.language)])


class CPrograms(_Programs, unittest.TestCase):
    language = "c"


class CppPrograms(_Programs, unittest.TestCase):
    language = "cpp"


class DPrograms(_Programs, unittest.TestCase):
    language = "d"


if __name__ == "__main__":
    unittest.main()
