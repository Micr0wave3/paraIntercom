/* Minimal host test harness. Each test file defines TESTs and a main() that
 * RUNs them and returns minitest_done(). A failed CHECK is reported with
 * file:line, marks the run failed, and aborts only the current test. */
#ifndef MINITEST_H
#define MINITEST_H

#include <stdio.h>
#include <string.h>

static int mt_failed_checks = 0;
static int mt_failed_tests = 0;
static int mt_run_tests = 0;
static int mt_current_failed = 0;

#define TEST(name) static void name(void)

#define MT_FAIL_(...)                                                      \
    do {                                                                   \
        printf("  FAIL %s:%d: ", __FILE__, __LINE__);                      \
        printf(__VA_ARGS__);                                               \
        printf("\n");                                                      \
        mt_failed_checks++;                                                \
        mt_current_failed = 1;                                             \
        return;                                                            \
    } while (0)

#define CHECK(cond)                                                        \
    do {                                                                   \
        if (!(cond)) MT_FAIL_("CHECK(%s)", #cond);                         \
    } while (0)

#define CHECK_EQ_INT(a, b)                                                 \
    do {                                                                   \
        long long mt_a_ = (long long)(a), mt_b_ = (long long)(b);          \
        if (mt_a_ != mt_b_)                                                \
            MT_FAIL_("%s == %s (got %lld, expected %lld)", #a, #b,         \
                     mt_a_, mt_b_);                                        \
    } while (0)

#define CHECK_EQ_STR(a, b)                                                 \
    do {                                                                   \
        const char *mt_a_ = (a), *mt_b_ = (b);                             \
        if (mt_a_ == NULL || mt_b_ == NULL || strcmp(mt_a_, mt_b_) != 0)   \
            MT_FAIL_("%s == %s (got \"%s\", expected \"%s\")", #a, #b,     \
                     mt_a_ ? mt_a_ : "(null)", mt_b_ ? mt_b_ : "(null)");  \
    } while (0)

#define CHECK_MEM(a, b, n)                                                 \
    do {                                                                   \
        if (memcmp((a), (b), (n)) != 0)                                    \
            MT_FAIL_("memcmp(%s, %s, %s) differs", #a, #b, #n);            \
    } while (0)

#define RUN(name)                                                          \
    do {                                                                   \
        mt_current_failed = 0;                                             \
        mt_run_tests++;                                                    \
        name();                                                            \
        if (mt_current_failed) {                                           \
            mt_failed_tests++;                                             \
            printf("FAIL %s\n", #name);                                    \
        } else {                                                           \
            printf("ok   %s\n", #name);                                    \
        }                                                                  \
    } while (0)

static int minitest_done(void) {
    printf("%d test(s), %d failed\n", mt_run_tests, mt_failed_tests);
    return mt_failed_tests ? 1 : 0;
}

#endif
