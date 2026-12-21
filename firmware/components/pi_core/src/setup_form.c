#include "pi_core/setup_form.h"

#include <stdbool.h>
#include <string.h>

static int hex_value(char c)
{
    if (c >= '0' && c <= '9')
        return c - '0';
    if (c >= 'a' && c <= 'f')
        return c - 'a' + 10;
    if (c >= 'A' && c <= 'F')
        return c - 'A' + 10;
    return -1;
}

/* Decode s[0..len) into dst (cap bytes with the NUL). False on a malformed
 * escape, a NUL byte, or a value that does not fit. */
static bool url_decode(const char *s, size_t len, char *dst, size_t cap, size_t *out_len)
{
    size_t n = 0;
    for (size_t i = 0; i < len; i++) {
        unsigned char c = (unsigned char)s[i];
        if (c == '+') {
            c = ' ';
        } else if (c == '%') {
            if (i + 2 >= len)
                return false;
            int hi = hex_value(s[i + 1]), lo = hex_value(s[i + 2]);
            if (hi < 0 || lo < 0)
                return false;
            c = (unsigned char)(hi * 16 + lo);
            i += 2;
        }
        if (c == 0 || n + 1 >= cap)
            return false;
        dst[n++] = (char)c;
    }
    dst[n] = '\0';
    *out_len = n;
    return true;
}

typedef struct { const char *v; size_t len; } field_t;

form_err_t setup_form_parse(const char *body, setup_form_t *out)
{
    field_t ssid = {NULL, 0}, pass = {NULL, 0}, name = {NULL, 0};
    memset(out, 0, sizeof *out);

    for (const char *p = body; *p != '\0';) {
        const char *end = strchr(p, '&');
        if (end == NULL)
            end = p + strlen(p);
        const char *eq = memchr(p, '=', (size_t)(end - p));
        if (eq != NULL && eq - p == 4) {
            field_t f = {eq + 1, (size_t)(end - eq - 1)};
            if (memcmp(p, "ssid", 4) == 0)
                ssid = f;
            else if (memcmp(p, "pass", 4) == 0)
                pass = f;
            else if (memcmp(p, "name", 4) == 0)
                name = f;
        }
        p = *end != '\0' ? end + 1 : end;
    }

    size_t n;
    if (ssid.v == NULL || !url_decode(ssid.v, ssid.len, out->ssid, sizeof out->ssid, &n) || n < 1)
        return FORM_E_SSID;
    if (pass.v != NULL &&
        (!url_decode(pass.v, pass.len, out->pass, sizeof out->pass, &n) || (n != 0 && (n < 8 || n > 63))))
        return FORM_E_PASS;

    char tmp[64];
    if (name.v == NULL || !url_decode(name.v, name.len, tmp, sizeof tmp, &n))
        return FORM_E_NAME;
    size_t start = 0, stop = n;
    while (start < stop && tmp[start] == ' ')
        start++;
    while (stop > start && tmp[stop - 1] == ' ')
        stop--;
    if (stop - start < 1 || stop - start > PI_NAME_MAX)
        return FORM_E_NAME;
    for (size_t i = start; i < stop; i++) {
        unsigned char c = (unsigned char)tmp[i];
        if (c < 0x20 || c == 0x7F)
            return FORM_E_NAME;
    }
    memcpy(out->name, tmp + start, stop - start);
    out->name[stop - start] = '\0';
    return FORM_OK;
}

const char *setup_form_error_text(form_err_t e)
{
    switch (e) {
    case FORM_OK:
        return "";
    case FORM_E_SSID:
        return "Enter the Wi-Fi network name (1 to 32 characters).";
    case FORM_E_PASS:
        return "The Wi-Fi password must be 8 to 63 characters, or empty for an open network.";
    case FORM_E_NAME:
        return "Enter a name for this unit: 1 to 15 characters "
               "(accented letters and emoji count as 2 to 4).";
    }
    return "Something in the form is not valid.";
}
