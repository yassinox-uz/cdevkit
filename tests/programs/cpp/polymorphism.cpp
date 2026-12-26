// Virtual functions, abstract classes, override and dynamic_cast.
#include "check.h"
#include <memory>
#include <string>
#include <vector>

static int destroyed = 0;

class Shape {
public:
    virtual ~Shape() { destroyed++; }                  // virtual: deleted through a Shape pointer
    virtual double area() const = 0;
    virtual std::string name() const { return "shape"; }
    std::string describe() const { return name() + " " + std::to_string(static_cast<int>(area())); }
};

class Rectangle : public Shape {
public:
    Rectangle(double w, double h) : w_(w), h_(h) {}
    double area() const override { return w_ * h_; }
    std::string name() const override { return "rectangle"; }

private:
    double w_, h_;
};

class Square final : public Rectangle {
public:
    explicit Square(double side) : Rectangle(side, side) {}
    std::string name() const override { return "square"; }
};

class Blob : public Shape {
public:
    double area() const override { return 7; }
};

int main() {
    {
        std::vector<std::unique_ptr<Shape>> shapes;
        shapes.push_back(std::make_unique<Rectangle>(2, 3));
        shapes.push_back(std::make_unique<Square>(4));
        shapes.push_back(std::make_unique<Blob>());
        CHECK(shapes[0]->describe() == "rectangle 6");
        CHECK(shapes[1]->describe() == "square 16");
        CHECK(shapes[2]->describe() == "shape 7");
        CHECK(dynamic_cast<Rectangle*>(shapes[1].get()) != nullptr);     // a square is a rectangle
        CHECK(dynamic_cast<Square*>(shapes[0].get()) == nullptr);
        double total = 0;
        for (const auto& s : shapes) total += s->area();
        CHECK(total == 29);
        CHECK(destroyed == 0);
    }
    CHECK(destroyed == 3);
    return check_done();
}
