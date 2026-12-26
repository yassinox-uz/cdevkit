// Throwing, catching, cleaning up on the way out.
#include "check.h"
#include <exception>
#include <stdexcept>
#include <string>
#include <vector>

struct Trace {
    std::string& log;
    char name;
    Trace(std::string& l, char n) : log(l), name(n) { log += n; }
    ~Trace() { log += static_cast<char>(name - 'a' + 'A'); }
};

class ParseError : public std::runtime_error {
public:
    ParseError(const std::string& what, int line) : std::runtime_error(what), line_(line) {}
    int line() const { return line_; }

private:
    int line_;
};

static int parse(const std::string& text, int line) {
    try {
        std::size_t used = 0;
        int n = std::stoi(text, &used);
        if (used != text.size()) throw ParseError("characters after the number", line);
        return n;
    } catch (const std::invalid_argument&) {
        throw ParseError("not a number", line);
    }
}

int main() {
    std::string log;
    try {
        Trace a(log, 'a'), b(log, 'b');
        throw 5;
    } catch (int n) {
        log += std::to_string(n);
    }
    CHECK(log == "abBA5");                             // destroyed in reverse, before the handler

    CHECK(parse("12", 1) == 12);
    try {
        parse("12x", 4);
        CHECK(false);
    } catch (const ParseError& e) {
        CHECK(e.line() == 4);
        CHECK(e.what() == std::string("characters after the number"));
    }
    std::string caught;
    try { parse("abc", 1); } catch (const std::exception& e) { caught = e.what(); }    // by the base class
    CHECK(caught == "not a number");

    bool out_of_range = false;
    try { (void)std::vector<int>(3).at(3); } catch (const std::out_of_range&) { out_of_range = true; }
    CHECK(out_of_range);

    std::exception_ptr saved;
    try { throw std::logic_error("later"); } catch (...) { saved = std::current_exception(); }
    try { std::rethrow_exception(saved); } catch (const std::logic_error& e) { caught = e.what(); }
    CHECK(caught == "later");
    return check_done();
}
