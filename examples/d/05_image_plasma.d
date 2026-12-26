/* 05_image_plasma.d: draws waves of colour and saves them as plasma.bmp, in the folder the
   program runs from. The pixels are computed on every core: `parallel` is all it takes.
   See c/05_image_gradient.c for how a BMP file works. */
module image_plasma;

import std.bitmanip : nativeToLittleEndian;
import std.math : PI, hypot, sin;
import std.parallelism : parallel;
import std.range : iota;
import std.stdio;

enum width = 640, height = 400;
enum rowSize = (3 * width + 3) & ~3;             // each row is padded to a multiple of 4 bytes

ubyte shade(double wave) { return cast(ubyte)(127.5 * (1 + sin(wave * PI))); }

void main() {
    auto pixels = new ubyte[rowSize * height];
    foreach (y; parallel(iota(height)))
        foreach (x; 0 .. width) {
            const u = 8.0 * x / width, v = 8.0 * y / width;
            const wave = (sin(u) + sin(v + u / 2) + sin(hypot(u - 4, v - 2.5) * 2)) / 1.5;
            const at = rowSize * y + 3 * x;
            pixels[at] = shade(wave + 1.3);      // blue, green, red
            pixels[at + 1] = shade(wave + 0.6);
            pixels[at + 2] = shade(wave);
        }

    ubyte[54] header;
    void put(size_t at, uint value) { header[at .. at + 4] = nativeToLittleEndian(value); }
    header[0 .. 2] = ['B', 'M'];
    put(2, cast(uint)(header.length + pixels.length));
    put(10, header.length);
    put(14, 40);
    put(18, width);
    put(22, height);
    header[26] = 1;
    header[28] = 24;
    put(34, cast(uint) pixels.length);

    auto file = File("plasma.bmp", "wb");
    file.rawWrite(header[]);
    file.rawWrite(pixels);
    writefln("Saved plasma.bmp (%dx%d). It is in the current folder.", width, height);
}
