// A value class: constructors, operators, comparison, streaming.
#include "check.h"
#include <numeric>
#include <sstream>
#include <stdexcept>

class Fraction {
public:
    Fraction(long long top = 0, long long bottom = 1) : top_(top), bottom_(bottom) {
        if (bottom_ == 0) throw std::invalid_argument("zero below the line");
        const long long g = std::gcd(top_, bottom_) * (bottom_ < 0 ? -1 : 1);
        top_ /= g;
        bottom_ /= g;
    }

    long long top() const { return top_; }
    long long bottom() const { return bottom_; }

    Fraction& operator+=(const Fraction& o) { return *this = Fraction(top_ * o.bottom_ + o.top_ * bottom_, bottom_ * o.bottom_); }
    Fraction& operator*=(const Fraction& o) { return *this = Fraction(top_ * o.top_, bottom_ * o.bottom_); }
    Fraction operator-() const { return {-top_, bottom_}; }
    Fraction& operator++() { return *this += 1; }
    Fraction operator++(int) { Fraction old = *this; ++*this; return old; }
    explicit operator double() const { return static_cast<double>(top_) / static_cast<double>(bottom_); }

    friend Fraction operator+(Fraction a, const Fraction& b) { return a += b; }
    friend Fraction operator*(Fraction a, const Fraction& b) { return a *= b; }
    friend bool operator==(const Fraction& a, const Fraction& b) { return a.top_ == b.top_ && a.bottom_ == b.bottom_; }
    friend bool operator<(const Fraction& a, const Fraction& b) { return a.top_ * b.bottom_ < b.top_ * a.bottom_; }
    friend std::ostream& operator<<(std::ostream& out, const Fraction& f) {
        out << f.top_;
        return f.bottom_ == 1 ? out : out << '/' << f.bottom_;
    }

private:
    long long top_, bottom_;
};

int main() {
    const Fraction half(1, 2), third(1, 3);
    CHECK(half + third == Fraction(5, 6));
    CHECK(half * third == Fraction(1, 6));
    CHECK(Fraction(2, 4) == half);                     // reduced
    CHECK(Fraction(1, -2).bottom() == 2);              // the sign is above the line
    CHECK(-half + half == 0);                          // 0 becomes a Fraction
    CHECK(third < half && !(half < third));
    CHECK(static_cast<double>(half) == 0.5);

    Fraction f = half;
    CHECK(f++ == half);
    CHECK(f == Fraction(3, 2));
    CHECK(++f == Fraction(5, 2));

    std::ostringstream out;
    out << Fraction(6, 4) << ' ' << Fraction(8, 4);
    CHECK(out.str() == "3/2 2");
    bool refused = false;
    try { Fraction bad(1, 0); (void)bad; } catch (const std::invalid_argument&) { refused = true; }
    CHECK(refused);
    return check_done();
}
