#include "minitest.h"
#include "pi_core/text.h"

static char out[32];

TEST(test_ascii_unchanged)
{
    CHECK_EQ_INT(text_ascii("Kitchen 2", out, sizeof out), 9);
    CHECK_EQ_STR(out, "Kitchen 2");
}

TEST(test_accents_folded)
{
    text_ascii("K\xC3\xBC" "che", out, sizeof out);            /* Küche */
    CHECK_EQ_STR(out, "Kuche");
    text_ascii("Stra\xC3\x9F" "e \xC3\x89t\xC3\xA9", out, sizeof out);   /* Straße Été */
    CHECK_EQ_STR(out, "Strasse Ete");
}

TEST(test_other_scripts_become_question_marks)
{
    text_ascii("\xD0\x9A\xD1\x83\xD1\x85\xD0\xBD\xD1\x8F", out, sizeof out);   /* Кухня */
    CHECK_EQ_STR(out, "?????");
    text_ascii("Home \xF0\x9F\x8F\xA0", out, sizeof out);         /* emoji */
    CHECK_EQ_STR(out, "Home ?");
    text_ascii("bad \xC3", out, sizeof out);                       /* truncated sequence */
    CHECK_EQ_STR(out, "bad ?");
}

TEST(test_fits_cap)
{
    CHECK_EQ_INT(text_ascii("Stra\xC3\x9F" "e", out, 6), 5);
    CHECK_EQ_STR(out, "Stras");
    CHECK_EQ_INT(text_ascii("abc", out, 1), 0);
    CHECK_EQ_STR(out, "");
}

int main(void)
{
    RUN(test_ascii_unchanged);
    RUN(test_accents_folded);
    RUN(test_other_scripts_become_question_marks);
    RUN(test_fits_cap);
    return minitest_done();
}
