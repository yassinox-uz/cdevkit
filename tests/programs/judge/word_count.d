// Word frequencies with an associative array and multiSort.
import std.algorithm : multiSort, splitter;
import std.ascii : isAlpha;
import std.stdio;
import std.string : toLower;

void main() {
    int[string] counts;
    foreach (line; stdin.byLineCopy)
        foreach (word; line.toLower.splitter!(c => !isAlpha(c)))
            if (word.length) counts[word]++;
    auto words = counts.keys;
    words.multiSort!((a, b) => counts[a] > counts[b], (a, b) => a < b);
    foreach (word; words) writeln(word, " ", counts[word]);
}
