/* The OLED fonts are ASCII-only: fold UTF-8 names for display. */
#ifndef PI_TEXT_H
#define PI_TEXT_H

#include <stddef.h>

/* Copy utf8 into out (cap bytes with the NUL) as ASCII: Latin-1 accented
 * letters lose their accents (ü -> u, ß -> ss), any other non-ASCII
 * character becomes '?'. Returns the length written. */
size_t text_ascii(const char *utf8, char *out, size_t cap);

#endif
