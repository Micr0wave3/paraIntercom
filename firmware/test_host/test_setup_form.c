#include <string.h>

#include "minitest.h"
#include "pi_core/setup_form.h"

static setup_form_t f;

TEST(test_basic)
{
    CHECK_EQ_INT(setup_form_parse("ssid=HomeNet&pass=secret123&name=Kitchen", &f), FORM_OK);
    CHECK_EQ_STR(f.ssid, "HomeNet");
    CHECK_EQ_STR(f.pass, "secret123");
    CHECK_EQ_STR(f.name, "Kitchen");
    /* order is free, unknown fields are ignored */
    CHECK_EQ_INT(setup_form_parse("name=Attic&x=1&pass=&ssid=My+Wifi&submit=Save", &f), FORM_OK);
    CHECK_EQ_STR(f.ssid, "My Wifi");
    CHECK_EQ_STR(f.pass, "");
    CHECK_EQ_STR(f.name, "Attic");
    CHECK_EQ_STR(setup_form_error_text(FORM_OK), "");
}

TEST(test_escaped_specials)
{
    CHECK_EQ_INT(setup_form_parse("ssid=a&pass=a%26b%3Dc%2Bd+e%25&name=K", &f), FORM_OK);
    CHECK_EQ_STR(f.pass, "a&b=c+d e%");
    CHECK_EQ_INT(setup_form_parse("ssid=%2fsl%2Fash&pass=&name=K", &f), FORM_OK);
    CHECK_EQ_STR(f.ssid, "/sl/ash");      /* hex digits in either case */
}

TEST(test_utf8_name)
{
    CHECK_EQ_INT(setup_form_parse("ssid=a&pass=&name=K%C3%BCche", &f), FORM_OK);
    CHECK_EQ_STR(f.name, "K\xC3\xBC" "che");
    CHECK_EQ_INT(setup_form_parse("ssid=a&pass=&name=Home+%F0%9F%8F%A0", &f), FORM_OK);
    CHECK_EQ_STR(f.name, "Home \xF0\x9F\x8F\xA0");     /* 9 bytes */
    /* 12 ASCII + a 4-byte emoji = 16 bytes: too long */
    CHECK_EQ_INT(setup_form_parse("ssid=a&pass=&name=Living+room+%F0%9F%8F%A0", &f), FORM_E_NAME);
}

TEST(test_name_trimmed)
{
    CHECK_EQ_INT(setup_form_parse("ssid=a&pass=&name=+++Kitchen++", &f), FORM_OK);
    CHECK_EQ_STR(f.name, "Kitchen");
    /* 15 bytes after trimming, more before */
    CHECK_EQ_INT(setup_form_parse("ssid=a&pass=&name=++Upstairs+Office++", &f), FORM_OK);
    CHECK_EQ_STR(f.name, "Upstairs Office");
    CHECK_EQ_INT(setup_form_parse("ssid=a&pass=&name=+++", &f), FORM_E_NAME);
}

TEST(test_name_too_long_rejected)
{
    CHECK_EQ_INT(setup_form_parse("ssid=a&pass=&name=Upstairs+Offices", &f), FORM_E_NAME);
    CHECK(strstr(setup_form_error_text(FORM_E_NAME), "15") != NULL);
}

TEST(test_name_control_chars_rejected)
{
    CHECK_EQ_INT(setup_form_parse("ssid=a&pass=&name=Kit%0Achen", &f), FORM_E_NAME);
    CHECK_EQ_INT(setup_form_parse("ssid=a&pass=&name=Kit%7Fchen", &f), FORM_E_NAME);
    CHECK_EQ_INT(setup_form_parse("ssid=a&pass=&name=Kit%00chen", &f), FORM_E_NAME);
}

TEST(test_short_password_rejected)
{
    CHECK_EQ_INT(setup_form_parse("ssid=a&pass=1234567&name=K", &f), FORM_E_PASS);
    CHECK_EQ_INT(setup_form_parse("ssid=a&pass=12345678&name=K", &f), FORM_OK);
    char body[200] = "ssid=a&name=K&pass=";
    size_t n = strlen(body);
    memset(body + n, 'p', 63);
    body[n + 63] = '\0';
    CHECK_EQ_INT(setup_form_parse(body, &f), FORM_OK);
    CHECK_EQ_INT(strlen(f.pass), 63);
    strcat(body, "p");                    /* 64 */
    CHECK_EQ_INT(setup_form_parse(body, &f), FORM_E_PASS);
    CHECK(strlen(setup_form_error_text(FORM_E_PASS)) > 0);
}

TEST(test_open_network_allowed)
{
    CHECK_EQ_INT(setup_form_parse("ssid=Cafe&pass=&name=K", &f), FORM_OK);
    CHECK_EQ_STR(f.pass, "");
    CHECK_EQ_INT(setup_form_parse("ssid=Cafe&name=K", &f), FORM_OK);   /* field left out */
    CHECK_EQ_STR(f.pass, "");
}

TEST(test_missing_ssid)
{
    CHECK_EQ_INT(setup_form_parse("pass=secret123&name=K", &f), FORM_E_SSID);
    CHECK_EQ_INT(setup_form_parse("ssid=&pass=secret123&name=K", &f), FORM_E_SSID);
    char body[200] = "pass=&name=K&ssid=";
    size_t n = strlen(body);
    memset(body + n, 's', 33);
    body[n + 33] = '\0';
    CHECK_EQ_INT(setup_form_parse(body, &f), FORM_E_SSID);    /* 33 bytes */
    body[n + 32] = '\0';
    CHECK_EQ_INT(setup_form_parse(body, &f), FORM_OK);         /* 32 bytes */
    CHECK(strlen(setup_form_error_text(FORM_E_SSID)) > 0);
}

TEST(test_bad_percent_escape_rejected)
{
    CHECK_EQ_INT(setup_form_parse("ssid=a%G1&pass=&name=K", &f), FORM_E_SSID);
    CHECK_EQ_INT(setup_form_parse("ssid=a&pass=secret12%&name=K", &f), FORM_E_PASS);
    CHECK_EQ_INT(setup_form_parse("ssid=a&pass=&name=K%4", &f), FORM_E_NAME);
    CHECK_EQ_INT(setup_form_parse("", &f), FORM_E_SSID);
    CHECK_EQ_INT(setup_form_parse("&&==&", &f), FORM_E_SSID);
}

int main(void)
{
    RUN(test_basic);
    RUN(test_escaped_specials);
    RUN(test_utf8_name);
    RUN(test_name_trimmed);
    RUN(test_name_too_long_rejected);
    RUN(test_name_control_chars_rejected);
    RUN(test_short_password_rejected);
    RUN(test_open_network_allowed);
    RUN(test_missing_ssid);
    RUN(test_bad_percent_escape_rejected);
    return minitest_done();
}
