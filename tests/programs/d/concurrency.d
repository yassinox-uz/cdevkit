// Threads: parallel loops, tasks, messages, atomics. Data is not shared unless it says so.
import common.check;
import core.atomic : atomicLoad, atomicOp;
import core.thread : Thread;
import std.algorithm : map, sum;
import std.concurrency : ownerTid, receiveOnly, send, spawn;
import std.parallelism : parallel, task, taskPool;
import std.range : iota;

int perThread;                                         // a global: each thread has its own
shared int together;                                   // shared: one for all

void squareServer() {
    while (true) {
        int n = receiveOnly!int;               // const would be sent back as another type
        if (n < 0) return;
        ownerTid.send(n * n);
    }
}

static int slowly(int x) { return x + 1; }

int main() {
    auto squares = new long[1000];
    foreach (i, ref s; parallel(squares)) s = cast(long) i * i;
    check(squares.sum == 332_833_500);
    check(taskPool.reduce!"a + b"(0L, iota(1, 1001)) == 500_500);

    auto later = task!slowly(41);
    later.executeInNewThread();
    check(later.yieldForce == 42);

    auto server = spawn(&squareServer);
    int[] answers;
    foreach (n; [3, 4]) {
        server.send(n);
        answers ~= receiveOnly!int;
    }
    server.send(-1);
    check(answers == [9, 16]);

    Thread[] threads;
    foreach (_; 0 .. 4)
        threads ~= new Thread({
            foreach (i; 0 .. 1000) {
                perThread++;
                atomicOp!"+="(together, 1);
            }
        }).start();
    foreach (t; threads) t.join();
    check(atomicLoad(together) == 4000);
    check(perThread == 0);
    return done();
}
