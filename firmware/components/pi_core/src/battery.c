#include "pi_core/battery.h"

static const struct { int mv, pct; } curve[] = {
    {3400, 0}, {3500, 5}, {3600, 12}, {3700, 30}, {3750, 42},
    {3800, 55}, {3900, 70}, {4000, 82}, {4100, 92}, {4200, 100},
};
#define CURVE_N ((int)(sizeof curve / sizeof curve[0]))

int battery_mv_from_adc(int adc_mv)
{
    return adc_mv * 2;
}

int battery_percent(int mv)
{
    if (mv <= curve[0].mv)
        return 0;
    for (int i = 1; i < CURVE_N; i++) {
        if (mv <= curve[i].mv) {
            int dmv = curve[i].mv - curve[i - 1].mv;
            int dpct = curve[i].pct - curve[i - 1].pct;
            return curve[i - 1].pct + (mv - curve[i - 1].mv) * dpct / dmv;
        }
    }
    return 100;
}
