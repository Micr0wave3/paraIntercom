#include "minitest.h"
#include "pi_core/volume.h"

static int16_t buf[4];

static void fill(int16_t a, int16_t b)
{
    buf[0] = a;
    buf[1] = b;
    buf[2] = a;
    buf[3] = b;
}

TEST(test_unity_at_9)
{
    /* the gain table's 256 (Q8 unity) is at level 9; see ledger ruling */
    fill(1234, -32768);
    volume_apply(buf, 4, 9);
    CHECK_EQ_INT(buf[0], 1234);
    CHECK_EQ_INT(buf[1], -32768);
}

TEST(test_mute_at_0)
{
    fill(30000, -30000);
    volume_apply(buf, 4, 0);
    for (int i = 0; i < 4; i++)
        CHECK_EQ_INT(buf[i], 0);
}

TEST(test_saturates_at_10)
{
    fill(30000, -30000);
    volume_apply(buf, 4, 10);
    CHECK_EQ_INT(buf[0], 32767);
    CHECK_EQ_INT(buf[1], -32768);
    fill(1000, -1000);
    volume_apply(buf, 4, 10);
    CHECK_EQ_INT(buf[0], 1000 * 362 / 256);
    CHECK_EQ_INT(buf[1], -1000 * 362 / 256);
}

TEST(test_half_at_5)
{
    fill(1000, -1000);
    volume_apply(buf, 4, 5);
    CHECK_EQ_INT(buf[0], 250);
    CHECK_EQ_INT(buf[1], -250);
    CHECK_EQ_INT(buf[2], 250);
}

TEST(test_level_out_of_range_clamped)
{
    fill(1000, -1000);
    volume_apply(buf, 4, 11);
    CHECK_EQ_INT(buf[0], 1000 * 362 / 256);
    fill(1000, -1000);
    volume_apply(buf, 4, -1);
    CHECK_EQ_INT(buf[0], 0);
}

TEST(test_default_is_audible)
{
    CHECK(VOLUME_DEFAULT > 0 && VOLUME_DEFAULT <= VOLUME_MAX);
}

int main(void)
{
    RUN(test_unity_at_9);
    RUN(test_mute_at_0);
    RUN(test_saturates_at_10);
    RUN(test_half_at_5);
    RUN(test_level_out_of_range_clamped);
    RUN(test_default_is_audible);
    return minitest_done();
}
