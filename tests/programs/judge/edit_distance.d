// Levenshtein distance is in D's standard library.
import std.algorithm : levenshteinDistance;
import std.array : split;
import std.stdio;

void main() {
    foreach (line; stdin.byLineCopy) {
        const words = line.split;
        if (words.length == 2) writeln(levenshteinDistance(words[0], words[1]));
    }
}
