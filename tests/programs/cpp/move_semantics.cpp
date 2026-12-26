// A class that owns memory: copy, move, and which one is used when.
#include "check.h"
#include <algorithm>
#include <cstddef>
#include <utility>
#include <vector>

class Buffer {
public:
    static int copies, moves;

    explicit Buffer(std::size_t n = 0) : size_(n), data_(n ? new int[n]() : nullptr) {}
    Buffer(const Buffer& o) : Buffer(o.size_) {
        std::copy(o.data_, o.data_ + size_, data_);
        copies++;
    }
    Buffer(Buffer&& o) noexcept : size_(std::exchange(o.size_, 0)), data_(std::exchange(o.data_, nullptr)) { moves++; }
    Buffer& operator=(Buffer o) noexcept {             // by value: copies or moves as needed
        std::swap(size_, o.size_);
        std::swap(data_, o.data_);
        return *this;
    }
    ~Buffer() { delete[] data_; }

    std::size_t size() const { return size_; }
    int& operator[](std::size_t i) { return data_[i]; }

private:
    std::size_t size_;
    int* data_;
};
int Buffer::copies = 0;
int Buffer::moves = 0;

static Buffer make(int first) {
    Buffer b(3);
    b[0] = first;
    return b;
}

int main() {
    Buffer a = make(7);
    CHECK(Buffer::copies == 0);                        // returning never copies

    Buffer b = a;
    b[0] = 1;
    CHECK(Buffer::copies == 1 && a[0] == 7);

    Buffer c = std::move(a);
    CHECK(c[0] == 7 && Buffer::copies == 1);
    CHECK(a.size() == 0);                              // our class promises it is empty

    a = b;
    CHECK(Buffer::copies == 2 && a[0] == 1);
    a = make(9);
    CHECK(Buffer::copies == 2 && a[0] == 9);

    std::vector<Buffer> list;
    for (int i = 0; i < 20; i++) list.push_back(make(i));
    CHECK(Buffer::copies == 2);                        // growing moves, because the move is noexcept
    CHECK(list[13][0] == 13);
    CHECK(Buffer::moves > 20);
    return check_done();
}
