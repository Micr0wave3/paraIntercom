#include <string.h>

#include "minitest.h"
#include "pi_core/peers.h"

static peers_t t;

TEST(test_add_and_find)
{
    peers_init(&t);
    CHECK_EQ_INT(t.n, 0);
    CHECK(peers_seen(&t, 1, "Kitchen", true, 100));
    CHECK_EQ_INT(t.n, 1);
    const peer_t *p = peers_find(&t, 1);
    CHECK(p != NULL);
    CHECK_EQ_STR(p->name, "Kitchen");
    CHECK(p->on_usb);
    CHECK_EQ_INT(p->last_seen_ms, 100);
    CHECK(peers_find(&t, 2) == NULL);
}

TEST(test_rename_returns_true)
{
    peers_init(&t);
    CHECK(peers_seen(&t, 1, "Kitchen", true, 100));
    CHECK(!peers_seen(&t, 1, "Kitchen", true, 200));
    CHECK_EQ_INT(peers_find(&t, 1)->last_seen_ms, 200);
    CHECK(!peers_seen(&t, 1, "Kitchen", false, 300));   /* power source alone: not news */
    CHECK(!peers_find(&t, 1)->on_usb);
    CHECK(peers_seen(&t, 1, "Attic", false, 400));
    CHECK_EQ_STR(peers_find(&t, 1)->name, "Attic");
    CHECK_EQ_INT(t.n, 1);
}

TEST(test_long_name_truncated)
{
    peers_init(&t);
    CHECK(peers_seen(&t, 1, "A very long room name", false, 0));
    CHECK_EQ_INT(strlen(peers_find(&t, 1)->name), PI_NAME_MAX);
    CHECK_EQ_STR(peers_find(&t, 1)->name, "A very long roo");
}

TEST(test_sorted_case_insensitive)
{
    const peer_t *out[PEERS_MAX];
    peers_init(&t);
    peers_seen(&t, 3, "attic", false, 0);
    peers_seen(&t, 1, "Kitchen", false, 0);
    peers_seen(&t, 2, "bath", false, 0);
    CHECK_EQ_INT(peers_sorted(&t, out, PEERS_MAX), 3);
    CHECK_EQ_STR(out[0]->name, "attic");
    CHECK_EQ_STR(out[1]->name, "bath");
    CHECK_EQ_STR(out[2]->name, "Kitchen");
    /* ties by id */
    peers_seen(&t, 9, "HALL", false, 0);
    peers_seen(&t, 4, "hall", false, 0);
    CHECK_EQ_INT(peers_sorted(&t, out, PEERS_MAX), 5);
    CHECK_EQ_INT(out[2]->id, 4);
    CHECK_EQ_INT(out[3]->id, 9);
    /* a short output array gets the first entries of the order */
    CHECK_EQ_INT(peers_sorted(&t, out, 2), 2);
    CHECK_EQ_STR(out[0]->name, "attic");
    CHECK_EQ_STR(out[1]->name, "bath");
}

TEST(test_expiry_after_timeout)
{
    peers_init(&t);
    peers_seen(&t, 1, "Kitchen", false, 0);
    peers_seen(&t, 2, "Attic", false, 60000);
    CHECK_EQ_INT(peers_expire(&t, 120000), 0);
    CHECK(peers_find(&t, 1) != NULL);
    CHECK_EQ_INT(peers_expire(&t, 120001), 1);
    CHECK(peers_find(&t, 1) == NULL);
    CHECK(peers_find(&t, 2) != NULL);
    CHECK_EQ_INT(t.n, 1);
}

TEST(test_expiry_across_millis_wrap)
{
    peers_init(&t);
    peers_seen(&t, 1, "Kitchen", false, 0xFFFFFF00u);
    CHECK_EQ_INT(peers_expire(&t, 0x00000100u), 0);
    CHECK(peers_find(&t, 1) != NULL);
    CHECK_EQ_INT(peers_expire(&t, 0xFFFFFF00u + PEER_TIMEOUT_MS + 1), 1);
}

TEST(test_full_table_replaces_oldest)
{
    char name[8];
    peers_init(&t);
    for (uint32_t i = 0; i < PEERS_MAX; i++) {
        name[0] = (char)('a' + i);
        name[1] = '\0';
        peers_seen(&t, 100 + i, name, false, i == 7 ? 500 : 1000 + i);
    }
    CHECK_EQ_INT(t.n, PEERS_MAX);
    CHECK(peers_seen(&t, 999, "new", false, 2000));
    CHECK_EQ_INT(t.n, PEERS_MAX);
    CHECK(peers_find(&t, 107) == NULL);
    CHECK(peers_find(&t, 999) != NULL);
    for (uint32_t i = 0; i < PEERS_MAX; i++)
        if (i != 7)
            CHECK(peers_find(&t, 100 + i) != NULL);
}

int main(void)
{
    RUN(test_add_and_find);
    RUN(test_rename_returns_true);
    RUN(test_long_name_truncated);
    RUN(test_sorted_case_insensitive);
    RUN(test_expiry_after_timeout);
    RUN(test_expiry_across_millis_wrap);
    RUN(test_full_table_replaces_oldest);
    return minitest_done();
}
