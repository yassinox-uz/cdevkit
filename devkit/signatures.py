"""Parameter hints for the launcher's editor, as VS Code shows them: type `printf(` and a box
above the cursor shows `int printf(const char *format, ...)` with the parameter you are
typing in bold.

Signatures come from two places: the functions defined or declared in the file itself
(read with a regular expression, good enough for ordinary C, C++ and D), and a table of the
library functions people call most, one for C and C++ and one for D. Pure Python, no Qt: tested in test_core.py.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import dlang


@dataclass
class Signature:
    name: str                  # "printf", "std::sort", "push_back"
    params: list[str]          # ["const char *format", "..."]
    returns: str = ""          # "int"
    doc: str = ""              # one short line: what it does
    line: int = 0              # 1-based line in the file; 0 for a library function

    def label(self) -> str:
        return f"{self.returns + ' ' if self.returns else ''}{self.name}({', '.join(self.params)})"

    def param_for(self, index: int) -> int | None:
        """Which parameter the index-th argument fills (the last one, if it is a ...)."""
        if not self.params:
            return None
        if index < len(self.params):
            return index
        return len(self.params) - 1 if self.params[-1].strip().endswith("...") else None


def _lib(spec: str, doc: str) -> Signature:
    """'int printf(const char *format, ...)' -> Signature."""
    m = re.match(r"^(.*?)([\w:~]+)\((.*)\)$", spec.strip())
    assert m, spec
    params = [p.strip() for p in _split_top(m.group(3))] if m.group(3).strip() else []
    return Signature(m.group(2), params, m.group(1).strip(), doc)


def _split_top(text: str) -> list[str]:
    """Split on the commas that are not inside (), <>, [] or {}."""
    parts, depth, cur = [], 0, []
    for ch in text:
        if ch in "(<[{":
            depth += 1
        elif ch in ")>]}":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return parts


_KEYWORDS = {"if", "for", "while", "switch", "return", "sizeof", "catch", "else", "do", "case", "new", "delete",
             "decltype", "alignof", "static_assert", "typeid", "throw", "operator"}
_DEF = re.compile(
    r"^[ \t]*(?:template\s*<[^>]*>\s*)?"                     # template <typename T>
    r"(?P<ret>(?:[\w:<>,*&\s]+?[\s*&]+))"                     # return type: int, const std::string &, T*
    r"(?P<name>[A-Za-z_][\w:~]*)\s*"                          # name, Class::name
    r"\((?P<params>[^()]*(?:\([^()]*\)[^()]*)*)\)"            # (params), one level of nested ()
    r"\s*(?:const\s*)?(?:noexcept\s*)?(?:->\s*[\w:<>]+\s*)?[{;]",
    re.M)


# D: "int[] f(T)(T[] a, int n = 0) pure if (isNumeric!T) {". The list before the last one holds
# the template's parameters, and arrays and associative arrays are part of the type.
_DEF_D = re.compile(
    r"^[ \t]*(?P<ret>(?:[\w!.\[\]*@]+(?:\([\w!. ]*\)[\[\]*]*)?[ \t*]+)+?)"
    r"(?P<name>[A-Za-z_]\w*)\s*"
    r"(?:\([^()]*\)\s*)?"
    r"\((?P<params>[^()]*(?:\([^()]*\)[^()]*)*)\)"
    r"[^;{}()=]*(?:if\s*\([^{};]*\)\s*)?(?:\{|;|=>)", re.M)
_KEYWORDS_D = {"foreach", "foreach_reverse", "cast", "assert", "mixin", "version", "debug", "import", "with",
               "synchronized", "typeof", "is", "in", "out", "alias", "module", "scope", "pragma", "enum"}


def file_functions(text: str, language: str = "cpp") -> list[Signature]:
    """Functions defined or declared in a C, C++ or D file, in order, each name once (the
    first: usually the prototype or the definition with parameter names)."""
    is_d = language == "d"
    clean = dlang.strip_noise(text) if is_d else _strip_comments_and_strings(text)
    skipped = _KEYWORDS | _KEYWORDS_D if is_d else _KEYWORDS
    seen: dict[str, Signature] = {}
    for m in (_DEF_D if is_d else _DEF).finditer(clean):
        name = m.group("name")
        short = name.split("::")[-1]
        ret = " ".join(m.group("ret").split())
        if (not ret.rstrip("*& ") or short in skipped or ret.split()[0] in skipped
                or "<<" in ret or "=" in ret):
            continue
        params_text = " ".join(m.group("params").split())
        params = [] if params_text in ("", "void") else [p.strip() for p in _split_top(params_text)]
        if not all(_looks_like_parameter(p) for p in params):
            continue                          # "Point p(1, 2);" builds an object, it declares nothing
        line = clean.count("\n", 0, m.start("name")) + 1
        if short not in seen:
            seen[short] = Signature(name, params, ret, "", line)
    return list(seen.values())


_TYPE_WORDS = {"int", "char", "double", "float", "long", "short", "unsigned", "signed", "bool", "void", "size_t",
               "auto", "string", "FILE", "uint", "ulong", "ubyte", "byte", "ushort", "real", "dchar", "wchar"}


def _looks_like_parameter(p: str) -> bool:
    """'int x', 'const char *s', 'std::vector<int> &v', 'int', '...' yes; '1', 'x', '"a"' no."""
    p = p.split("=")[0].strip()               # default value
    if p in ("...",) or p.endswith("..."):
        return True
    if not p or p[0].isdigit() or p[0] in "\"'-+(":
        return False
    words = re.findall(r"[A-Za-z_]\w*", p)
    return len(words) >= 2 or any(ch in p for ch in "*&:<[") or (len(words) == 1 and words[0] in _TYPE_WORDS)


def _strip_comments_and_strings(text: str) -> str:
    """Comments and string contents replaced by spaces (line breaks kept), so a ( or a ,
    inside them is not taken for code and line numbers stay right."""
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(ch if ch == "\n" else " " for ch in text[i:j]))
            i = j
        elif c in "\"'":
            j = i + 1
            while j < n and text[j] != c and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            j = min(j + 1, n)
            out.append(c + " " * max(0, j - i - 2) + (c if j - i >= 2 else ""))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def call_at(text_before: str) -> tuple[str, int] | None:
    """The call the cursor is inside: (function name as written, index of the argument
    being typed), or None. `text_before` is the code up to the cursor."""
    code = _strip_comments_and_strings(text_before[-4000:])
    depth, index = 0, 0
    i = len(code) - 1
    while i >= 0:
        c = code[i]
        if c in ")]}":
            depth += 1
        elif c in "[{":
            if depth == 0:
                return None                   # inside an array index or a block, not a call
            depth -= 1
        elif c == "(":
            if depth == 0:
                # f(, max<int>( in C++, to!int( and map!(a => a)( in D
                m = re.search(r"([A-Za-z_][\w:]*)(?:!(?:\w+|\([^()]*\))|\s*<[^<>()]*>)?\s*$", code[:i])
                if not m:
                    return None
                name = m.group(1)
                if name.split("::")[-1] in _KEYWORDS:
                    return None
                return name, index
            depth -= 1
        elif c == "," and depth == 0:
            index += 1
        elif c == ";" and depth == 0:
            return None
        i -= 1
    return None


def signatures_for(name: str, file_sigs: list[Signature], language: str = "cpp") -> list[Signature]:
    """The file's own function first (it may shadow a library name), then the library's."""
    short = name.split("::")[-1]
    own = [s for s in file_sigs if s.name.split("::")[-1] == short]
    return own + (LIBRARY_D if language == "d" else LIBRARY).get(short, [])


def best_overload(sigs: list[Signature], index: int) -> int:
    """The first overload that has a parameter for the index-th argument."""
    for i, s in enumerate(sigs):
        if s.param_for(index) is not None:
            return i
    return 0


# name -> overloads. Keys are the name as typed before "(" without "std::" (std::sort and
# sort both find "sort"); member functions (v.push_back) are listed by their own name.
LIBRARY: dict[str, list[Signature]] = {}
_LIBRARY_SPECS = [
    # ---- C: stdio
    ("int printf(const char *format, ...)", "Print formatted text: %d int, %ld long, %f double, %s string, %c char."),
    ("int scanf(const char *format, ...)", "Read formatted input; pass addresses (&x). Returns how many values were read."),
    ("int fprintf(FILE *stream, const char *format, ...)", "printf to a file, or to stderr."),
    ("int fscanf(FILE *stream, const char *format, ...)", "scanf from a file."),
    ("int sprintf(char *buffer, const char *format, ...)", "printf into a string. Prefer snprintf: it cannot overflow."),
    ("int snprintf(char *buffer, size_t size, const char *format, ...)", "printf into a string of at most size - 1 characters."),
    ("int puts(const char *text)", "Print text and a newline."),
    ("int putchar(int c)", "Print one character."),
    ("int getchar(void)", "Read one character, or EOF."),
    ("char *fgets(char *buffer, int size, FILE *stream)", "Read a line (keeps the \\n). NULL at the end of the input."),
    ("FILE *fopen(const char *path, const char *mode)", "Open a file: mode \"r\", \"w\", \"a\", \"rb\", \"wb\". NULL on failure."),
    ("int fclose(FILE *stream)", "Close a file opened with fopen."),
    ("size_t fread(void *buffer, size_t size, size_t count, FILE *stream)", "Read count items of size bytes."),
    ("size_t fwrite(const void *buffer, size_t size, size_t count, FILE *stream)", "Write count items of size bytes."),
    # ---- C: stdlib, string, math
    ("void *malloc(size_t size)", "Allocate size bytes (not cleared). Free it with free()."),
    ("void *calloc(size_t count, size_t size)", "Allocate count * size bytes, set to zero."),
    ("void *realloc(void *pointer, size_t size)", "Grow or shrink a block from malloc; may move it."),
    ("void free(void *pointer)", "Give back memory from malloc, calloc or realloc."),
    ("void qsort(void *base, size_t count, size_t size, int (*compare)(const void *, const void *))",
     "Sort an array; compare returns < 0, 0 or > 0."),
    ("int abs(int x)", "Absolute value of an int (labs for long, llabs for long long, fabs for double)."),
    ("int atoi(const char *text)", "Text to int (no error check: prefer strtol)."),
    ("long strtol(const char *text, char **end, int base)", "Text to long, in base 2 to 36; end points after the number."),
    ("int rand(void)", "A pseudo-random number from 0 to RAND_MAX."),
    ("void srand(unsigned seed)", "Seed rand(), often with time(NULL)."),
    ("void exit(int status)", "End the program now: 0 means success."),
    ("void *memset(void *dest, int value, size_t count)", "Set count bytes to value (0 to clear an array)."),
    ("void *memcpy(void *dest, const void *src, size_t count)", "Copy count bytes; the areas must not overlap (memmove if they do)."),
    ("void *memmove(void *dest, const void *src, size_t count)", "Copy count bytes, even when the areas overlap."),
    ("size_t strlen(const char *text)", "Length of a string, without the final \\0."),
    ("char *strcpy(char *dest, const char *src)", "Copy a string, \\0 included. dest must be big enough."),
    ("char *strncpy(char *dest, const char *src, size_t count)", "Copy at most count characters (may leave no \\0)."),
    ("int strcmp(const char *a, const char *b)", "Compare strings: 0 if equal, < 0 if a comes first."),
    ("int strncmp(const char *a, const char *b, size_t count)", "Compare at most count characters."),
    ("char *strcat(char *dest, const char *src)", "Append src to dest."),
    ("char *strchr(const char *text, int c)", "First c in text, or NULL."),
    ("char *strstr(const char *text, const char *part)", "First place part appears in text, or NULL."),
    ("double sqrt(double x)", "Square root."),
    ("double pow(double base, double exponent)", "base to the power exponent. For integers, a loop is exact."),
    ("double fabs(double x)", "Absolute value of a double."),
    ("double floor(double x)", "Round down."),
    ("double ceil(double x)", "Round up."),
    ("double round(double x)", "Round to the nearest, halves away from zero."),
    ("double sin(double radians)", "Sine; cos and tan work the same way."),
    ("double cos(double radians)", "Cosine."),
    ("double exp(double x)", "e to the power x."),
    ("double log(double x)", "Natural logarithm (log2, log10 for other bases)."),
    ("double hypot(double x, double y)", "sqrt(x*x + y*y) without overflow."),
    ("time_t time(time_t *out)", "Seconds since 1970; time(NULL) is the usual call."),
    ("void assert(expression)", "Stop the program with the line number if expression is false."),
    # ---- C++: algorithms and utilities
    ("void std::sort(RandomIt first, RandomIt last)", "Sort [first, last) in increasing order."),
    ("void std::sort(RandomIt first, RandomIt last, Compare comp)", "Sort with comp(a, b) = true when a comes first."),
    ("void std::stable_sort(RandomIt first, RandomIt last, Compare comp)", "Sort, keeping the order of equal elements."),
    ("void std::reverse(BidirIt first, BidirIt last)", "Reverse [first, last)."),
    ("const T &std::max(const T &a, const T &b)", "The larger of a and b (both of the same type)."),
    ("const T &std::min(const T &a, const T &b)", "The smaller of a and b (both of the same type)."),
    ("void std::swap(T &a, T &b)", "Exchange a and b."),
    ("T std::accumulate(InputIt first, InputIt last, T init)", "init plus every element; 0LL as init for a long long sum."),
    ("ForwardIt std::lower_bound(ForwardIt first, ForwardIt last, const T &value)", "First element >= value, in a sorted range."),
    ("ForwardIt std::upper_bound(ForwardIt first, ForwardIt last, const T &value)", "First element > value, in a sorted range."),
    ("bool std::binary_search(ForwardIt first, ForwardIt last, const T &value)", "Is value in the sorted range?"),
    ("InputIt std::find(InputIt first, InputIt last, const T &value)", "First element equal to value, or last."),
    ("void std::fill(ForwardIt first, ForwardIt last, const T &value)", "Set every element to value."),
    ("void std::iota(ForwardIt first, ForwardIt last, T value)", "Fill with value, value + 1, value + 2..."),
    ("ForwardIt std::max_element(ForwardIt first, ForwardIt last)", "Iterator to the largest element."),
    ("ForwardIt std::min_element(ForwardIt first, ForwardIt last)", "Iterator to the smallest element."),
    ("difference_type std::count(InputIt first, InputIt last, const T &value)", "How many elements equal value."),
    ("ForwardIt std::unique(ForwardIt first, ForwardIt last)", "Remove consecutive duplicates; erase from the result to the end."),
    ("bool std::next_permutation(BidirIt first, BidirIt last)", "Next arrangement in order; false after the last one."),
    ("T std::gcd(M m, N n)", "Greatest common divisor (C++17, <numeric>)."),
    ("std::pair<T1, T2> std::make_pair(T1 first, T2 second)", "A pair without writing its type."),
    ("std::string std::to_string(value)", "A number as text."),
    ("int std::stoi(const std::string &text)", "Text to int; throws if it is not a number (stoll, stod for others)."),
    ("std::istream &std::getline(std::istream &in, std::string &line)", "Read a whole line (without the \\n)."),
    # ---- C++: members of the standard containers
    ("void push_back(const T &value)", "Add value at the end."),
    ("void emplace_back(Args&&... args)", "Build a new element at the end from args."),
    ("void pop_back()", "Remove the last element."),
    ("iterator insert(const_iterator pos, const T &value)", "Insert value before pos (sets and maps: insert(value))."),
    ("iterator erase(const_iterator pos)", "Remove the element at pos (sets and maps also: erase(key))."),
    ("void resize(size_type count)", "Make it hold count elements."),
    ("void reserve(size_type capacity)", "Allocate room for capacity elements at once (no new elements)."),
    ("std::string substr(size_type pos, size_type count)", "count characters from pos (to the end if count is left out)."),
    ("size_type find(const std::string &part, size_type pos)", "Where part starts, or std::string::npos."),
    ("reference at(size_type index)", "Element at index, checked: throws std::out_of_range."),
    ("size_type count(const Key &key)", "1 if key is in the set or map, else 0."),
    ("bool contains(const Key &key)", "Is key in the set or map? (C++20)"),
]
for _spec, _doc in _LIBRARY_SPECS:
    _sig = _lib(_spec, _doc)
    LIBRARY.setdefault(_sig.name.split("::")[-1], []).append(_sig)

LIBRARY_D: dict[str, list[Signature]] = {}
_LIBRARY_D_SPECS = [
    # ---- std.stdio
    ("void writeln(Args args...)", "Print the values one after the other, then a new line."),
    ("void write(Args args...)", "Print the values, without a new line."),
    ("void writefln(string format, Args args...)", "Print with a format: %s any value, %d int, %.2f, %(%s %) an array."),
    ("void writef(string format, Args args...)", "writefln without the new line."),
    ("uint readf(string format, T* values...)", "Read values: readf(\" %d %d\", &a, &b). A space in the format skips blanks."),
    ("string readln()", "Read a line (keeps the \\n). Empty at the end of the input."),
    ("File File(string name, string mode)", "Open a file: mode \"r\" (default), \"w\", \"a\", \"rb\". Throws if it cannot."),
    # ---- std.conv, std.string, std.format
    ("T to(value)", "Convert: to!int(\"42\"), to!string(3.5). Throws a ConvException if the text does not fit."),
    ("string format(string format, Args args...)", "writef's result as a string."),
    ("string strip(string text)", "Without the blanks at both ends."),
    ("string[] split(string text, string separator)", "The parts between separators (blanks if left out)."),
    ("string join(string[] parts, string separator)", "One string from many."),
    ("string replace(string text, string from, string to)", "Every occurrence replaced."),
    ("ptrdiff_t indexOf(string text, char c)", "Where c (or a string) first appears, or -1."),
    ("string toUpper(string text)", "In capitals (toLower for the opposite)."),
    # ---- std.algorithm, std.range, std.array
    ("SortedRange sort(T[] values)", "Sort in place; sort!((a, b) => a > b) for another order."),
    ("Range map(Range values)", "map!(x => x * 2): each value transformed, computed when it is read. .array to store it."),
    ("Range filter(Range values)", "filter!(x => x > 0): the values that pass the test. .array to store them."),
    ("T reduce(T seed, Range values)", "reduce!((a, b) => a + b): combine the values from left to right."),
    ("T fold(Range values, T seed)", "fold!((a, b) => a + b): combine the values from left to right."),
    ("T sum(Range values)", "The total; sum(values, 0L) for a long total."),
    ("T max(T a, T b, ...)", "The largest argument. For an array: maxElement."),
    ("T min(T a, T b, ...)", "The smallest argument. For an array: minElement."),
    ("T maxElement(Range values)", "The largest value of a range."),
    ("T minElement(Range values)", "The smallest value of a range."),
    ("bool canFind(Range values, T value)", "Is value in the range?"),
    ("Range find(Range values, T value)", "The range from the first value on; empty if it is not there."),
    ("ptrdiff_t countUntil(Range values, T value)", "Index of the first value, or -1."),
    ("size_t count(Range values, T value)", "How many elements equal value."),
    ("bool startsWith(Range values, Range prefix)", "Does it begin with prefix? (endsWith for the end)"),
    ("Range uniq(Range values)", "Without consecutive duplicates: sort first."),
    ("bool any(Range values)", "any!(x => x > 0): does one value pass the test?"),
    ("bool all(Range values)", "all!(x => x > 0): do all the values pass the test?"),
    ("void swap(T a, T b)", "Exchange a and b."),
    ("void reverse(T[] values)", "Reverse in place (retro reads backwards without changing it)."),
    ("bool nextPermutation(T[] values)", "Next arrangement in order; false after the last one."),
    ("Range iota(T begin, T end, T step)", "begin, begin + step... before end. iota(n) counts from 0."),
    ("Range zip(Range a, Range b)", "Pairs (a[0], b[0]), (a[1], b[1])..."),
    ("Range enumerate(Range values)", "Each value with its index."),
    ("Range take(Range values, size_t count)", "The first count values."),
    ("Range drop(Range values, size_t count)", "Without the first count values."),
    ("Range chunks(Range values, size_t size)", "Slices of size values."),
    ("T[] array(Range values)", "Store a range in a new array."),
    ("Appender appender()", "appender!string: builds an array piece by piece, fast (put, then [])."),
    # ---- arrays, exceptions, numbers
    ("void reserve(size_t capacity)", "Make room for capacity elements at once."),
    ("bool remove(Key key)", "Take key out of an associative array."),
    ("V get(Key key, V fallback)", "The value of key, or fallback if it is not there."),
    ("T enforce(T value, string message)", "Throw an Exception with message if value is false."),
    ("Tuple tuple(Args args...)", "Several values in one: t[0], t[1]."),
    ("T gcd(T a, T b)", "Greatest common divisor (std.numeric)."),
    ("T abs(T x)", "Absolute value (std.math)."),
    ("double sqrt(double x)", "Square root (std.math)."),
    ("T pow(T base, U exponent)", "base to the power exponent; base ^^ exponent does the same."),
    ("T uniform(T low, T high)", "A random number, low included and high excluded (std.random)."),
]
for _spec, _doc in _LIBRARY_D_SPECS:
    _sig = _lib(_spec, _doc)
    LIBRARY_D.setdefault(_sig.name, []).append(_sig)
