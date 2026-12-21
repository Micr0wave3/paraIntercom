#include "minitest.h"
#include "pi_core/battery.h"

TEST(test_endpoints)
{
    CHECK_EQ_INT(battery_percent(3400), 0);
    CHECK_EQ_INT(battery_percent(4200), 100);
}

TEST(test_clamps)
{
    CHECK_EQ_INT(battery_percent(3000), 0);
    CHECK_EQ_INT(battery_percent(0), 0);
    CHECK_EQ_INT(battery_percent(4350), 100);
}

TEST(test_interpolates)
{
    CHECK_EQ_INT(battery_percent(3850), 62);
    CHECK_EQ_INT(battery_percent(3725), 36);
    CHECK_EQ_INT(battery_percent(3700), 30);    /* table points exactly */
    CHECK_EQ_INT(battery_percent(4100), 92);
    CHECK_EQ_INT(battery_percent(3450), 2);     /* 0 + 50/100 * 5 = 2.5, floor */
}

TEST(test_monotonic)
{
    int prev = 0;
    for (int mv = 3300; mv <= 4300; mv++) {
        int p = battery_percent(mv);
        CHECK(p >= prev);
        prev = p;
    }
}

TEST(test_adc_divider)
{
    CHECK_EQ_INT(battery_mv_from_adc(2000), 4000);
    CHECK_EQ_INT(battery_mv_from_adc(0), 0);
}

int main(void)
{
    RUN(test_endpoints);
    RUN(test_clamps);
    RUN(test_interpolates);
    RUN(test_monotonic);
    RUN(test_adc_divider);
    return minitest_done();
}
