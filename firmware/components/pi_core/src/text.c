#include "pi_core/text.h"

#include <stdint.h>

/* ASCII stand-ins for U+00C0..U+00FF */
static const char *const latin1[64] = {
    "A", "A", "A", "A", "A", "A", "AE", "C", "E", "E", "E", "E", "I", "I", "I", "I",
    "D", "N", "O", "O", "O", "O", "O", "x", "O", "U", "U", "U", "U", "Y", "Th", "ss",
    "a", "a", "a", "a", "a", "a", "ae", "c", "e", "e", "e", "e", "i", "i", "i", "i",
    "d", "n", "o", "o", "o", "o", "o", "/", "o", "u", "u", "u", "u", "y", "th", "y",
};

/* Decode one UTF-8 character at s; returns its length (1 for a bad byte,
 * with *cp = 0xFFFD). */
static size_t next_char(const unsigned char *s, uint32_t *cp)
{
    size_t len = s[0] >= 0xF0 ? 4 : s[0] >= 0xE0 ? 3 : s[0] >= 0xC0 ? 2 : 1;
    if (len == 1) {
        *cp = s[0] < 0x80 ? s[0] : 0xFFFD;
        return 1;
    }
    uint32_t v = s[0] & (0x3F >> (len - 1));
    for (size_t i = 1; i < len; i++) {
        if ((s[i] & 0xC0) != 0x80) {
            *cp = 0xFFFD;
            return 1;
        }
        v = (v << 6) | (s[i] & 0x3F);
    }
    *cp = v;
    return len;
}

size_t text_ascii(const char *utf8, char *out, size_t cap)
{
    const unsigned char *s = (const unsigned char *)utf8;
    size_t n = 0;
    if (cap == 0)
        return 0;
    while (*s != '\0') {
        uint32_t cp;
        s += next_char(s, &cp);
        const char *rep = "?";
        char one[2] = {0, 0};
        if (cp < 0x80) {
            one[0] = (char)cp;
            rep = one;
        } else if (cp >= 0xC0 && cp <= 0xFF) {
            rep = latin1[cp - 0xC0];
        }
        for (; *rep != '\0' && n + 1 < cap; rep++)
            out[n++] = *rep;
        if (*rep != '\0')
            break;
    }
    out[n] = '\0';
    return n;
}
