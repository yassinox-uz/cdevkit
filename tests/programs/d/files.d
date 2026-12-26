// Files: write, read by line, binary records, folders.
import common.check;
import std.algorithm : map, sum;
import std.array : array, split;
import std.conv : to;
import std.exception : assertThrown;
import std.file;
import std.path : baseName, buildPath, extension, setExtension;
import std.stdio : File;

struct Record { int id; float score; }

int main() {
    const folder = "files_test_folder";
    mkdirRecurse(folder);
    scope (exit) rmdirRecurse(folder);                 // whatever happens below
    const text = buildPath(folder, "notes.txt");
    check(text.baseName == "notes.txt" && text.extension == ".txt");

    {
        auto f = File(text, "w");
        f.writeln("first 1");
        f.writefln("second %d", 2);
    }                                                  // closed here
    text.append("third 3\n");
    check(exists(text) && isFile(text) && isDir(folder));
    check(File(text).byLineCopy.array.length == 3);
    check(File(text).byLine.map!(line => line.split[1].to!int).sum == 6);
    check(text.readText.split.length == 6);

    const binary = text.setExtension("bin");
    Record[] records = [Record(1, 0.5), Record(2, 1.5), Record(3, 2.5)];
    std.file.write(binary, records);
    check(binary.getSize == 3 * Record.sizeof);
    check(cast(Record[]) std.file.read(binary) == records);
    {
        auto f = File(binary, "rb");
        f.seek(2 * Record.sizeof);
        Record[1] last;
        check(f.rawRead(last[]).length == 1 && last[0].id == 3);
    }
    check(dirEntries(folder, SpanMode.shallow).array.length == 2);
    remove(binary);
    check(!exists(binary));
    assertThrown!FileException(readText(binary));
    return done();
}
