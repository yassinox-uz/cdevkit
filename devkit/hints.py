"""Plain-English hints for the most common compiler and linker messages (GCC, and D's compilers).

After a failed build the launcher shows, under the compiler's own output, one short
"hint:" line per distinct problem: what the message means and the usual fix.
Pure Python, no Qt, so it is tested on its own (tests/test_core.py).
"""

from __future__ import annotations

import re

# (pattern on one line of GCC output, hint). {0}, {1}... are the pattern's groups.
RULES: list[tuple[re.Pattern, str]] = [(re.compile(p, re.I), h) for p, h in [
    # ---- D (DMD, LDC and GDC share their front end, so they share these messages; DMD quotes
    # with `backticks`, GDC with ‘these’)
    (r"semicolon needed to end declaration|semicolon expected|found [`‘]?.+?[`’]? when expecting [`‘]?;",
     "A semicolon is missing at the end of the statement before this one."),
    (r"found [`‘]?.+?[`’]? when expecting [`‘]?\)",
     "A closing bracket ) is missing: count the ( and ) on that line."),
    (r"matching [`‘]\}[`’] expected|unmatched [`‘]\{",
     "A closing brace }} is missing: a function, loop or if block is never closed."),
    (r"undefined identifier [`‘](writeln|writefln|writef|write|readln|readf|File)[`’]",
     "'{0}' comes from std.stdio: add  import std.stdio;  at the top."),
    (r"[`‘](\w+)[`’] is not defined, perhaps [`‘]import ([\w.]+);",
     "'{0}' comes from the module {1}: add  import {1};  at the top."),
    (r"undefined identifier [`‘](\w+)[`’]",
     "'{0}' is unknown here: check its spelling, declare it before using it, or import the module it comes from (std.stdio, std.algorithm, std.conv...)."),
    (r"has non-identifier characters in filename",
     "D takes a module's name from its file's, which must be letters, digits and _ and not start with a digit. Put  module some_name;  on the first line, or rename the file."),
    (r"unable to read module [`‘](\w+)[`’]|module [`‘](\w+)[`’] is in file .* which cannot be read",
     "The module '{0}' cannot be found: check the import's spelling, and that the file is next to this one (import a.b means a/b.d)."),
    (r"cannot implicitly convert expression .* of type [`‘](.+?)[`’] to [`‘](.+?)[`’]",
     "A value of type '{0}' is given where '{1}' is expected, and D will not lose information silently: convert it with to!{1}(x) (import std.conv) or cast({1}) x."),
    (r"no property [`‘](\w+)[`’] for",
     "'{0}' is neither a member of this type nor a function that takes it first: check the spelling, or import its module (std.algorithm, std.range, std.array, std.string)."),
    (r"cannot modify [`‘]?(const|immutable|inout)",
     "This is {0}, so it can never change: remove {0} from its declaration, or work on a copy (.dup)."),
    (r"is not callable using argument types",
     "The arguments do not match the function's parameters: compare their number and types with the declaration."),
    (r"has no [`‘]return[`’] statement, but is expected to return",
     "A function that should return a value can end without a return: add a return on every path."),
    (r"use [`‘]\{ \}[`’] for an empty statement",
     "A ; right after for(...), while(...) or if(...) is an empty body: remove it, or write {{ }} if you mean it."),
    (r"assignment cannot be used as a condition",
     "if (x = 5) assigns instead of comparing: write if (x == 5)."),
    (r"is shadowing variable",
     "A variable of an outer block already has this name, and D forbids hiding it: rename one of them."),
    (r"non-final [`‘]?switch[`’]? statement without a default|switch.* without a [`‘]?default",
     "Every switch in D needs a default: add  default: break;  (or use final switch with an enum)."),
    (r"subsystem must be defined|undefined symbol: main\b",
     "There is no main() function to start the program: this file is probably a module other files import, not a program."),
    (r"undefined symbol: (\S+)",
     "The linker cannot find the body of '{0}': its module is imported but not compiled, or a C library is missing. Try 'Compile every file in the folder'."),
    # ---- GCC
    (r"expected ['‘]?;['’]? before",
     "A semicolon is missing at the end of the line before this one (or of this statement)."),
    (r"expected ['‘]?\)['’]? before|expected ['‘]?\)['’]? at end of input",
     "A closing bracket ) is missing: count the ( and ) on that line."),
    (r"expected ['‘]?\}['’]? at end of input",
     "A closing brace } is missing: a function, loop or if block is never closed."),
    (r"expected (?:primary-expression|unqualified-id) before",
     "Something is written where a value or a name should be: often a stray symbol, a missing operand or a misplaced keyword."),
    (r"['‘](cout|cin|endl|cerr|string|vector|map|set|sort|swap|max|min)['’] (?:was not declared|is not a member)",
     "'{0}' lives in the std namespace: write std::{0}, and #include the header it comes from (<iostream>, <string>, <vector>, <algorithm>...)."),
    (r"['‘](\w+)['’] was not declared in this scope|use of undeclared identifier ['‘](\w+)['’]",
     "'{0}' is unknown here: check its spelling, declare it before using it, or add the #include (or std::) it needs."),
    (r"implicit declaration of function ['‘](\w+)['’]",
     "The function '{0}' is used before it is declared: add its #include (for example <stdio.h>, <string.h>, <math.h>) or a prototype above."),
    (r"fatal error: ([\w./]+): No such file or directory",
     "The header '{0}' cannot be found: check the name, use <...> for standard headers and \"...\" for your own, or add -Ifolder in Extra flags."),
    (r"undefined reference to [`‘]?main['’]?",
     "There is no main() function to start the program: this file is probably a library or a header part, not a program."),
    (r"undefined reference to [`‘]?([\w:~<>]+)",
     "The linker cannot find the body of '{0}': the function is declared but not defined, or its .c/.cpp file is not compiled. Try 'Compile every file in the folder'."),
    (r"multiple definition of [`‘]?([\w:]+)",
     "'{0}' is defined twice: a function or global defined in a header included by several files. Mark it inline, or move the definition into one .c/.cpp file."),
    (r"redefinition of ['‘]?([\w:]+)",
     "'{0}' is defined twice in the same file (or a header is included twice without an include guard / #pragma once)."),
    (r"conflicting types for ['‘](\w+)['’]",
     "Two declarations of '{0}' disagree: the prototype and the definition must have the same return type and parameters."),
    (r"invalid conversion from ['‘]([^'’]+)['’] to ['‘]([^'’]+)['’]",
     "A '{0}' is given where a '{1}' is expected: C++ will not convert it silently. Fix the type or add an explicit cast."),
    (r"cannot convert ['‘]([^'’]+)['’] to ['‘]([^'’]+)['’]",
     "A '{0}' cannot become a '{1}': check the argument types against the function's parameters."),
    (r"no matching function for call to ['‘]([^'’(]+)",
     "No version of '{0}' accepts these arguments: compare their number and types with the declaration (the notes below list the candidates)."),
    (r"no match for ['‘]operator(\S+)['’]",
     "The operator {0} is not defined for these types: for your own class, write an operator{0}, or compare/print a member instead."),
    (r"too few arguments to function",
     "The function is called with fewer arguments than it declares."),
    (r"too many arguments to function",
     "The function is called with more arguments than it declares."),
    (r"control reaches end of non-void function",
     "A function that should return a value can end without a return: add a return on every path."),
    (r"unused variable ['‘](\w+)['’]",
     "'{0}' is never used: remove it, or use it (warnings only, the program still builds)."),
    (r"comparison of integer expressions of different signedness",
     "An int is compared with an unsigned value (often v.size()): use size_t for the loop counter, or cast."),
    (r"format ['‘]%(\w+)['’] expects argument of type ['‘]([^'’]+)['’]",
     "printf's %{0} wants a '{1}': the format letter and the variable's type do not match (%d int, %ld long, %f double, %s char*, %zu size_t)."),
    (r"assignment to expression with array type|array type ['‘][^'’]+['’] is not assignable",
     "Arrays cannot be assigned with =: copy them element by element, with memcpy/strcpy, or use std::array / std::string."),
    (r"lvalue required as left operand of assignment",
     "The left side of = is not something you can assign to: maybe you meant == (comparison)."),
    (r"suggest parentheses around assignment used as truth value",
     "if (x = 5) assigns instead of comparing: write if (x == 5)."),
    (r"(?:is|was) used uninitiali[sz]ed",
     "A variable is read before it gets a value: give it a value when you declare it."),
    (r"['‘](\w+)['’] is not a member of ['‘]std['’]",
     "std::{0} needs a header (or a newer standard): check the #include and the C++ standard in the launcher."),
    (r"invalid use of incomplete type|forward declaration of",
     "A class is used before its full definition is seen: #include the header that defines it."),
    (r"passing ['‘]const [^'’]+['’] as ['‘]this['’] argument discards qualifiers",
     "A non-const member function is called on a const object: add const after the method's parameter list."),
    (r"this ['‘](?:if|for|while)['’] clause does not guard",
     "Misleading indentation: only the first line after an if/for/while without braces belongs to it. Add { }."),
    (r"stray ['‘]\\\d+['’] in program|stray ['‘].['’] in program",
     "An invalid character was found: often curly quotes or a non-breaking space pasted from a web page. Retype that line."),
    (r"(?:storage size of|array size).*(?:isn't known|is too large)|size of array ['‘]\w+['’] is too large",
     "The array size is unknown or too big for the stack: use a constant size, or std::vector / malloc for big arrays."),
    (r"jump to case label|crosses initialization of",
     "A variable is declared inside a switch case without braces: wrap that case's code in { }."),
    (r"ISO C\+\+ forbids variable length array",
     "int a[n] with n not constant is a GCC extension, not standard C++: use std::vector<int> a(n)."),
    (r"[‘']auto['’] .* (?:C\+\+11|-std=c\+\+11)|requires (?:-std=c\+\+|C\+\+)(\d+)",
     "This needs a newer C++ standard: pick c++{0} (or newer) in Language and standard."),
    (r"collect2(?:\.exe)?: error: ld returned 1 exit status",
     "The linking step failed: read the 'undefined reference' or 'multiple definition' lines above it."),
    (r"Permission denied|cannot open output file .*(?:Permission denied|Invalid argument)",
     "The executable cannot be written: it is probably still running (close its window, or press Stop) or blocked by an antivirus."),
]]

# Exit codes of a crashed program, with what usually causes them (completes toolchain.describe_exit).
CRASH_HINTS = {
    "sigsegv": "Segmentation fault: look for an index past the end of an array or vector, a null or freed pointer, or a pointer used before it points anywhere. The Debug run mode shows the exact line.",
    "sigfpe": "An integer division or modulo by zero.",
    "sigabrt": "The program called abort(): a failed assert, an uncaught C++ exception, or a corrupted heap (double free).",
    "sigill": "An undefined-behaviour trap fired (with 'Stop on undefined behaviour'): an overflow or a bad shift on the line the debugger shows.",
    "division by zero": "An integer division or modulo by zero.",
    "illegal instruction": "An undefined-behaviour trap fired (with 'Stop on undefined behaviour'): an overflow or a bad shift. The Debug run mode shows the line.",
    "access violation": "Look for an index past the end of an array or vector, a null or freed pointer, or a pointer used before it points anywhere. Building with -O0 -g and the Debug run mode shows the exact line.",
    "stack overflow": "Infinite or very deep recursion, or a huge local array: check the recursion's base case, or make big arrays global / std::vector.",
    "segmentation fault": "Look for an index past the end of an array or vector, a null or freed pointer, or a pointer used before it points anywhere. The Debug run mode shows the exact line.",
    "floating point": "An integer division or modulo by zero.",
    "abort": "The program called abort(): a failed assert, an uncaught C++ exception, or a corrupted heap (double free).",
}


def hints_for(lines: list[str], limit: int = 4) -> list[str]:
    """Distinct hints for compiler output lines, in order of first appearance."""
    out: list[str] = []
    seen: set[str] = set()
    for line in lines:
        for rx, text in RULES:
            m = rx.search(line)
            if not m:
                continue
            groups = [g for g in m.groups() if g] or [""]
            try:
                hint = text.format(*groups, *([""] * 3))
            except (IndexError, KeyError):
                hint = text
            key = rx.pattern + "|" + hint
            if key not in seen:
                seen.add(key)
                out.append(hint)
            break
        if len(out) >= limit:
            break
    return out


def crash_hint(description: str) -> str | None:
    low = description.lower()
    for key, text in CRASH_HINTS.items():
        if key in low:
            return text
    return None


# What the AddressSanitizer / UndefinedBehaviorSanitizer reports mean ("Memory checks" option),
# and the exceptions a D program ends with.
# Searched in the program's own output; the most specific first.
_D_THROWN = re.compile(r"^[\w.]+@\S.*\(\d+\)")      # an uncaught D exception: type@file(line)
RUNTIME_RULES: list[tuple[re.Pattern, str]] = [(re.compile(p, re.I), h) for p, h in [
    (r"ArrayIndexError@|RangeError@",
     "An index outside the array, or a key that is not in the associative array (test it with  key in aa  first). "
     "The number in brackets after the file's name is the line."),
    (r"ArraySliceError@",
     "A slice a[i .. j] outside the array: it needs i <= j <= a.length."),
    (r"AssertError@",
     "An assert, a contract or a unittest failed: the number in brackets is its line."),
    (r"ConvException@|ConvOverflowException@",
     "Text that is not a number of that type was converted: strip() the line first, and check that the input is what you expect."),
    (r"(?:Stdio|File|Errno)Exception@",
     "A file could not be opened, read or written: check its name and the folder the program runs in."),
    (r"AddressSanitizer: heap-buffer-overflow",
     "Out of bounds on the heap: an index one past the end of a vector, new[] or malloc block, or a size computed too small. "
     "The first 'at file:line' under the report is the bad access."),
    (r"AddressSanitizer: stack-buffer-overflow",
     "Out of bounds on a local array: the loop probably runs to <= n instead of < n, or the array is one element too short."),
    (r"AddressSanitizer: global-buffer-overflow",
     "Out of bounds on a global array: check the index against the array's size."),
    (r"AddressSanitizer: (?:heap-)?use-after-free",
     "Memory used after delete / free: a pointer or reference still points to an object that is gone "
     "(also: a reference into a vector that grew and moved its elements)."),
    (r"AddressSanitizer: stack-use-after-return|stack-use-after-scope",
     "A pointer or reference to a local variable is used after the function or block that owned it ended."),
    (r"AddressSanitizer: attempting double-free|double-free",
     "The same memory is freed twice: set the pointer to nullptr after delete, or let std::unique_ptr / std::vector own it."),
    (r"AddressSanitizer: (?:SEGV|segmentation).*address 0x0+\b|null pointer",
     "A null pointer is dereferenced: check the pointer before using it."),
    (r"AddressSanitizer: stack-overflow",
     "Infinite or very deep recursion: check the base case."),
    (r"LeakSanitizer: detected memory leaks",
     "Memory from new / malloc is never freed: free it, or use std::vector, std::string or std::unique_ptr, which free it for you."),
    (r"runtime error: signed integer overflow",
     "An int overflowed: use long long (or int64_t) for big values, sums and products."),
    (r"runtime error: shift exponent",
     "A shift by a negative amount or by at least the width of the type: 1 << 31 overflows an int, write 1LL << k."),
    (r"runtime error: (?:integer )?division by zero",
     "A division or modulo by zero."),
    (r"runtime error: index -?\d+ out of bounds",
     "An index outside a fixed-size array: check the loop bounds."),
    (r"runtime error: (?:load of|member access within|member call on) (?:null|misaligned)",
     "A null or badly aligned pointer is dereferenced."),
    (r"runtime error: load of value .* which is not a valid value",
     "A bool or enum holds garbage: usually a variable read before it was given a value."),
]]


def runtime_hints(lines: list[str], limit: int = 2) -> list[str]:
    """Hints for the reports in a program's output (at most `limit`): the sanitizers', and the
    errors D programs stop with (core.exception.ArrayIndexError@a.d(4): ...)."""
    out: list[str] = []
    for line in lines:
        if "Sanitizer" not in line and "runtime error:" not in line and not _D_THROWN.match(line):
            continue
        for rx, text in RUNTIME_RULES:
            if rx.search(line):
                if text not in out:
                    out.append(text)
                break
        if len(out) >= limit:
            break
    return out


TIME_LIMIT_HINT = ("The program was still running at the time limit: an infinite loop, a scanf / cin waiting "
                   "for input that never comes, or an algorithm too slow for this input (try -O2 first).")
