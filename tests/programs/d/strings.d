// Strings are immutable arrays of UTF-8: searching, splitting, formatting, Unicode.
import common.check;
import std.algorithm : canFind, count, endsWith, filter, reverse, startsWith;
import std.array : appender, array, join, replace, split;
import std.ascii : isAlphaNum;
import std.conv : ConvException, parse, to;
import std.format : format;
import std.range : retro, walkLength;
import std.string;

bool isPalindrome(string text) {
    const letters = text.filter!isAlphaNum.array.toLower;
    return letters.array == letters.retro.array;
}

int main() {
    string s = "Hello";
    s ~= ", world";
    check(s.length == 12 && s[0 .. 5] == "Hello");
    check(s.toUpper == "HELLO, WORLD");
    check(s.indexOf("world") == 7 && s.indexOf('z') == -1);
    check(s.startsWith("Hell") && s.endsWith("ld") && s.canFind("lo, w"));
    check(s.count('l') == 3);
    check(s.replace("world", "D") == "Hello, D");
    static assert(!__traits(compiles, s[0] = 'J'));    // characters never change in place
    char[] mutable = s.dup;
    mutable[0] = 'J';
    check(mutable == "Jello, world" && s[0] == 'H');

    check("  two words \n".strip == "two words");
    check("a,b,,c".split(",") == ["a", "b", "", "c"]);
    check(["x", "y"].join(" + ") == "x + y");
    check(isPalindrome("A man, a plan, a canal: Panama") && !isPalindrome("ab"));

    check("42".to!int + "0.5".to!double == 42.5);
    check(255.to!string(16) == "FF" && "ff".to!int(16) == 255);
    checkThrows!ConvException("4x".to!int);
    string rest = "12 apples";
    check(rest.parse!int == 12 && rest == " apples");

    check(format("%05.1f|%-4s|%x", 3.14159, "ab", 255) == "003.1|ab  |ff");
    check(format("%(%s, %)", [1, 2, 3]) == "1, 2, 3");
    auto text = appender!string;
    foreach (i; 0 .. 3) text ~= i.to!string;
    check(text[] == "012");

    string word = "naïve";
    check(word.length == 6 && word.walkLength == 5);   // bytes, characters
    int letters;
    foreach (dchar c; word) letters++;
    check(letters == 5);
    check(`C:\new`.length == 6 && r"\t".length == 2);  // raw strings
    return done();
}
