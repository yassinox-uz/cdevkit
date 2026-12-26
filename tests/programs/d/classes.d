// Classes, interfaces and references. Unlike structs, objects are never copied by =.
import common.check;
import std.algorithm : map, sum;

interface Named {
    string name() const;
    final string greeting() const { return "I am a " ~ name; }
}

abstract class Shape : Named {
    abstract double area() const;
    override bool opEquals(Object o) const {
        const other = cast(const Shape) o;             // null if o is not a Shape
        return other !is null && other.name == name && other.area == area;
    }
    override size_t toHash() const @trusted nothrow { return 0; }
    override string toString() const { return name; }
}

class Rectangle : Shape {
    protected double width, height;

    this(double width, double height) {
        this.width = width;
        this.height = height;
    }
    override double area() const { return width * height; }
    override string name() const { return "rectangle"; }
    void scale(double by) {
        width *= by;
        height *= by;
    }
}

final class Square : Rectangle {
    this(double side) { super(side, side); }
    override string name() const { return "square"; }
}

int main() {
    Shape[] shapes = [new Rectangle(2, 3), new Square(4)];
    check(shapes.map!(s => s.area).sum == 22);
    check(shapes[1].greeting == "I am a square");
    check(cast(Rectangle) shapes[1] !is null);
    check(cast(Square) shapes[0] is null);

    auto a = new Rectangle(1, 2);
    auto b = a;                                        // the same object
    b.scale(2);
    check(a.area == 8 && a is b);
    auto c = new Rectangle(2, 4);
    check(a == c && a !is c);                          // equal, but two objects
    check(a != new Square(2));
    check(typeid(shapes[1]).name == "classes.Square");
    check(shapes[0].toString == "rectangle");

    Rectangle nothing;
    check(nothing is null);
    Named named = new class Named {                    // an anonymous class
        string name() const { return "mystery"; }
    };
    check(named.greeting == "I am a mystery");
    return done();
}
