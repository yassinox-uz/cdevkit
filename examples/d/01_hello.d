/* 01_hello.d: the smallest check that the D compiler works.
   A D file is a module named after its file. This name starts with a digit, which a module's
   name may not, so the first line gives it one. */
module hello;

import std.compiler : name, version_major, version_minor;
import std.stdio;

void main() {
    writeln("Hello from D!");
    writefln("Compiled by %s, language version %d.%03d", name, version_major, version_minor);
}
