// Associative arrays: a hash table built into the language.
import common.check;
import std.algorithm : sort;
import std.array : array, byPair, split;

int main() {
    int[string] ages = ["ada": 36, "zoe": 31];
    ages["bob"] = 5;
    check(ages.length == 3 && ages["bob"] == 5);
    check(("eve" in ages) is null);
    if (auto age = "ada" in ages) *age += 1;           // a pointer to the value, or null
    check(ages["ada"] == 37);
    check(ages.get("eve", -1) == -1 && ages.length == 3);
    checkThrows!Error(cast(void) ages["eve"]);

    check(ages.remove("bob") && !ages.remove("bob"));
    check(ages.keys.sort.array == ["ada", "zoe"]);
    check(ages.values.sort.array == [31, 37]);

    int[string] counts;
    foreach (word; "red blue red green red blue".split) counts[word]++;    // starts at 0
    check(counts == ["red": 3, "blue": 2, "green": 1]);

    string[][int] byLength;
    foreach (word; ["one", "two", "three"]) byLength[cast(int) word.length] ~= word;
    check(byLength[3] == ["one", "two"]);

    struct Point { int x, y; }
    bool[Point] visited;
    visited[Point(1, 2)] = true;
    check(Point(1, 2) in visited && Point(2, 1) !in visited);

    int total;
    foreach (name, age; ages) total += age;
    check(total == 68);
    foreach (pair; ages.byPair) total -= pair.value;
    check(total == 0);
    auto same = ages;                                  // a second name for one table
    same["new"] = 1;
    check(("new" in ages) !is null);
    return done();
}
