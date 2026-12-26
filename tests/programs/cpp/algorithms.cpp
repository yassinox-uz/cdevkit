// <algorithm> and <numeric> instead of loops.
#include "check.h"
#include <algorithm>
#include <functional>
#include <iterator>
#include <numeric>
#include <string>
#include <vector>

int main() {
    std::vector<int> v{4, 8, 15, 16, 23, 42};
    CHECK(std::accumulate(v.begin(), v.end(), 0) == 108);
    CHECK(std::count_if(v.begin(), v.end(), [](int x) { return x % 2 == 0; }) == 4);
    CHECK(std::all_of(v.begin(), v.end(), [](int x) { return x > 0; }));
    CHECK(std::none_of(v.begin(), v.end(), [](int x) { return x > 42; }));
    CHECK(*std::find(v.begin(), v.end(), 15) == 15);
    CHECK(std::find(v.begin(), v.end(), 99) == v.end());

    std::vector<int> squares;
    std::transform(v.begin(), v.begin() + 3, std::back_inserter(squares), [](int x) { return x * x; });
    CHECK(squares == std::vector<int>{16, 64, 225});

    std::sort(v.begin(), v.end(), std::greater<>());
    CHECK(v.front() == 42 && std::is_sorted(v.rbegin(), v.rend()));
    v.erase(std::remove_if(v.begin(), v.end(), [](int x) { return x > 20; }), v.end());
    CHECK(v == std::vector<int>{16, 15, 8, 4});

    std::vector<std::string> words{"pear", "fig", "apple", "kiwi"};
    std::stable_sort(words.begin(), words.end(), [](auto& a, auto& b) { return a.size() < b.size(); });
    CHECK(words == std::vector<std::string>{"fig", "pear", "kiwi", "apple"});    // pear stays before kiwi

    std::vector<int> middle{9, 1, 8, 2, 7};
    std::nth_element(middle.begin(), middle.begin() + 2, middle.end());
    CHECK(middle[2] == 7);

    std::string abc = "abc";
    int orders = 1;
    while (std::next_permutation(abc.begin(), abc.end())) orders++;
    CHECK(orders == 6 && abc == "abc");

    std::vector<int> twice{1, 1, 2, 2, 2, 3};
    twice.erase(std::unique(twice.begin(), twice.end()), twice.end());
    CHECK(twice.size() == 3);
    std::rotate(twice.begin(), twice.begin() + 1, twice.end());
    CHECK(twice == std::vector<int>{2, 3, 1});
    std::vector<int> a{1, 2, 3}, b{4, 5, 6};
    CHECK(std::inner_product(a.begin(), a.end(), b.begin(), 0) == 32);
    return check_done();
}
