/* 02_input_sum.d: reads numbers until the input ends, and prints their sum and mean.
   In the launcher, type them in the Input box: 4 8 15 16 23 42 */
module input_sum;

import std.algorithm : map, sum;
import std.array : array, join, split;
import std.conv : ConvException, to;
import std.stdio;

int main() {
    double[] numbers;
    try {
        numbers = stdin.byLineCopy.map!split.join.map!(to!double).array;
    } catch (ConvException e) {
        stderr.writeln("only numbers, please: ", e.msg);
        return 1;
    }
    if (numbers.length == 0) {
        stderr.writeln("no input: type some numbers in the Input box");
        return 1;
    }
    writeln("count = ", numbers.length);
    writeln("sum = ", numbers.sum);
    writeln("mean = ", numbers.sum / numbers.length);
    return 0;
}
