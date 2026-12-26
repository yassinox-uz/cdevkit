// Exceptions, scope guards and contracts.
import common.check;
import std.conv : ConvException, to;
import std.exception : assertThrown, collectException, collectExceptionMsg, enforce;

class NoMoney : Exception {
    int missing;
    this(int missing) {
        super("not enough money");
        this.missing = missing;
    }
}

struct Account {
    private int balance;

    void withdraw(int amount)
    in (amount > 0, "a withdrawal is positive")        // checked on the way in
    out (; balance >= 0)                               // ... and on the way out
    {
        if (amount > balance) throw new NoMoney(amount - balance);
        balance -= amount;
    }
}

string steps(bool fail) {
    string log;
    void work() {
        log ~= "open ";
        scope (exit) log ~= "close ";                  // always, last
        scope (failure) log ~= "undo ";                // only when an exception leaves
        scope (success) log ~= "commit ";
        if (fail) throw new Exception("x");
        log ~= "write ";
    }
    try work();
    catch (Exception) log ~= "caught";
    return log;
}

int main() {
    check(steps(false) == "open write commit close ");
    check(steps(true) == "open undo close caught");

    auto account = Account(100);
    account.withdraw(30);
    check(account.balance == 70);
    try {
        account.withdraw(100);
        check(false, "it should have thrown");
    } catch (NoMoney e) {
        check(e.missing == 30 && e.msg == "not enough money");
    }
    checkThrows!Error(account.withdraw(-5));           // the contract
    check(account.balance == 70);

    assertThrown!ConvException("abc".to!int);
    check(collectException("5".to!int) is null);
    check(collectExceptionMsg(enforce(1 > 2, "one is less")) == "one is less");
    check(enforce(7) == 7);

    string order;
    try {
        try throw new Exception("first");
        finally order ~= "finally ";
    } catch (Exception e) order ~= e.msg;
    check(order == "finally first");
    return done();
}
