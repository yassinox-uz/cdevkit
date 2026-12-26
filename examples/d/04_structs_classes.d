/* 04_structs_classes.d: a struct is a value (copied by =), a class is a reference (shared by =).
   Also: an operator, an interface, and unit tests: with the extra flag -unittest they run, instead of main(). */
module structs_classes;

import std.math : PI, sqrt;
import std.stdio;

struct Vector {
    double x = 0, y = 0;

    double length() const { return sqrt(x * x + y * y); }
    Vector opBinary(string op : "+")(Vector other) const { return Vector(x + other.x, y + other.y); }
}

unittest {
    assert(Vector(3, 4).length == 5);
    assert(Vector(1, 2) + Vector(3, 4) == Vector(4, 6));
}

interface Shape {
    double area() const;
    string name() const;
}

class Circle : Shape {
    double radius;
    this(double radius) { this.radius = radius; }
    double area() const { return PI * radius * radius; }
    string name() const { return "circle"; }
}

class Rectangle : Shape {
    double width, height;
    this(double width, double height) {
        this.width = width;
        this.height = height;
    }
    double area() const { return width * height; }
    string name() const { return "rectangle"; }
}

void main() {
    auto a = Vector(3, 4);
    auto b = a;                     // a copy
    b.x = 100;
    writefln("a = (%s, %s), its length is %s", a.x, a.y, a.length);

    auto first = new Circle(1);
    auto second = first;            // the same circle
    second.radius = 2;
    writeln("first.radius = ", first.radius);

    Shape[] shapes = [first];
    shapes ~= new Rectangle(3, 5);  // an array of the interface holds any shape
    foreach (shape; shapes)
        writefln("%-10s area %6.2f", shape.name, shape.area);
}
