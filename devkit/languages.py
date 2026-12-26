"""The languages the DevKit knows: C, C++ and D. One table, read by every other module.

File extensions, names on screen, standards and the default of each language live here and
nowhere else, so the launcher, cdk, the mini card and the setup app always agree.
To teach the DevKit another language, start with an entry in LANGUAGES.
Pure data, no Qt.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Language:
    key: str                               # "c", "cpp", "d": used in settings and function arguments
    label: str                             # "C++": shown on screen
    extensions: tuple[str, ...]            # the first one is given to new files
    standards: tuple[str, ...]
    default_standard: str
    headers: tuple[str, ...]               # files that are included or imported, never run
    pack: str                              # the setup app's pack that installs its compiler
    flags_setting: str = "extra_flags"     # where the launcher keeps its extra flags
    flags_example: str = "-DDEBUG -lm"

    @property
    def extension(self) -> str:
        return self.extensions[0]


C = Language("c", "C", (".c",), ("c89", "c99", "c11", "c17", "c23"), "c17", (".h",), "Classic pack")
CPP = Language("cpp", "C++", (".cpp", ".cc", ".cxx", ".c++", ".cp"),
               ("c++98", "c++11", "c++14", "c++17", "c++20", "c++23", "c++26"), "c++20",
               (".hpp", ".hh", ".hxx", ".h++", ".inl", ".ipp", ".tpp"), "Classic pack")
# D has no -std flag: the language is D2, in the version of the installed compiler. Its flags are
# not GCC's (-DLOCAL means "write documentation" to DMD), so it keeps its own extra flags.
D = Language("d", "D", (".d",), ("d2",), "d2", (".di",), "D language pack",
             "extra_flags_d", "-version=LOCAL")

LANGUAGES: dict[str, Language] = {lang.key: lang for lang in (C, CPP, D)}
LABELS = {k: lang.label for k, lang in LANGUAGES.items()}
BY_LABEL = {lang.label: k for k, lang in LANGUAGES.items()}

SOURCE_EXTENSIONS: dict[str, str] = {ext: k for k, lang in LANGUAGES.items() for ext in lang.extensions}
HEADER_EXTENSIONS = {ext for lang in LANGUAGES.values() for ext in lang.headers}


def detect(path: str | Path) -> str | None:
    """"c", "cpp" or "d" from the file's extension; None for anything else."""
    return SOURCE_EXTENSIONS.get(Path(path).suffix.lower())


def names(last: str = "or") -> str:
    """'C, C++ or D', for sentences."""
    labels = list(LABELS.values())
    return ", ".join(labels[:-1]) + f" {last} {labels[-1]}"


def extension_list() -> str:
    """'.c, .cpp or .d': the extension each language's files usually have."""
    exts = [lang.extension for lang in LANGUAGES.values()]
    return ", ".join(exts[:-1]) + f" or {exts[-1]}"


def file_filter() -> str:
    """The filter of an Open dialog (Qt's syntax)."""
    def globs(exts) -> str:
        return " ".join(f"*{e}" for e in exts)
    parts = [f"{names('and')} sources ({globs(SOURCE_EXTENSIONS)})"]
    parts += [f"{lang.label} sources ({globs(lang.extensions)})" for lang in LANGUAGES.values()]
    return ";;".join([*parts, "All files (*)"])
