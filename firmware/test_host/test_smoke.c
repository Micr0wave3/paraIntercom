#include "minitest.h"

TEST(test_harness_runs) {
    CHECK_EQ_INT(1 + 1, 2);
}

int main(void) {
    RUN(test_harness_runs);
    return minitest_done();
}
