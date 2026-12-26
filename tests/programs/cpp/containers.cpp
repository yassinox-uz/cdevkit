// The standard containers, and what each is good at.
#include "check.h"
#include <array>
#include <deque>
#include <list>
#include <map>
#include <queue>
#include <set>
#include <string>
#include <unordered_set>
#include <vector>

int main() {
    std::vector<int> v{5, 3, 8};
    v.push_back(1);
    v.insert(v.begin() + 1, 9);
    CHECK(v == std::vector<int>{5, 9, 3, 8, 1});
    v.erase(v.begin());
    CHECK(v.front() == 9 && v.back() == 1 && v.size() == 4);

    std::array<int, 3> fixed{1, 2, 3};
    CHECK(fixed.size() == 3 && fixed.at(2) == 3);

    std::deque<int> d{2};
    d.push_front(1);
    d.push_back(3);
    CHECK(d[0] == 1 && d[2] == 3);

    std::list<int> a{1, 4}, b{2, 3};
    a.splice(std::next(a.begin()), b);                 // moves the nodes, copies nothing
    CHECK(a == std::list<int>{1, 2, 3, 4});
    CHECK(b.empty());

    std::map<std::string, int> ages{{"zoe", 31}, {"ada", 36}};
    ages["bob"] = 5;
    CHECK(ages.begin()->first == "ada");               // in order of the keys
    CHECK(ages.count("eve") == 0);
    CHECK(ages["eve"] == 0 && ages.size() == 4);       // [] creates what is missing
    auto [where, inserted] = ages.insert({"ada", 1});
    CHECK(!inserted && where->second == 36);

    std::set<int> s{5, 1, 5, 3};
    CHECK(s.size() == 3);
    CHECK(*s.lower_bound(2) == 3);
    std::multiset<int> m{5, 1, 5};
    CHECK(m.count(5) == 2);
    std::unordered_set<std::string> seen{"a", "b"};
    CHECK(seen.count("a") == 1);

    std::priority_queue<int> heap;
    for (int x : {3, 9, 4}) heap.push(x);
    CHECK(heap.top() == 9);
    heap.pop();
    CHECK(heap.top() == 4);
    return check_done();
}
