/// check.h for the D programs in this folder. D knows who called: no macro is needed.
module common.check;

import std.stdio;

private int total, failed;

/// Counts one check, and prints where it is if `ok` is false.
void check(bool ok, string what = "", string file = __FILE__, size_t line = __LINE__) {
    total++;
    if (ok) return;
    failed++;
    writefln("%s:%s: failed: %s", file, line, what);
}

/// Did the call throw an E?
void checkThrows(E : Throwable = Exception)(lazy void call, string file = __FILE__, size_t line = __LINE__) {
    bool thrown;
    try call();
    catch (E) thrown = true;
    check(thrown, "nothing thrown", file, line);
}

/// Says how many passed: main() returns it.
int done() {
    if (failed) writefln("%s of %s checks failed", failed, total);
    else writefln("%s checks passed", total);
    return failed != 0;
}
