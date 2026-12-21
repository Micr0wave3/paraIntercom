/* 18650 state of charge from its voltage (resting, light load). */
#ifndef PI_BATTERY_H
#define PI_BATTERY_H

#define BATTERY_CRITICAL_MV 3450   /* below this: save power, warn, refuse calls */
#define BATTERY_LOW_PCT 10

/* The cell is read through a 1 MOhm / 1 MOhm divider. */
int battery_mv_from_adc(int adc_mv);

/* Piecewise-linear Li-ion curve, integer floor, clamped to 0..100. */
int battery_percent(int mv);

#endif
