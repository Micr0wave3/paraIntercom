/* The setup page's form (application/x-www-form-urlencoded). */
#ifndef PI_SETUP_FORM_H
#define PI_SETUP_FORM_H

#include "pi_core/protocol.h"

typedef struct {
    char ssid[33];
    char pass[65];
    char name[PI_NAME_MAX + 1];
} setup_form_t;

typedef enum { FORM_OK, FORM_E_SSID, FORM_E_PASS, FORM_E_NAME } form_err_t;

/* Parse fields ssid, pass and name in any order; other fields are ignored.
 * Rules: SSID 1-32 bytes; password empty (open network) or 8-63 bytes;
 * name trimmed of spaces, 1-15 bytes (UTF-8 allowed), no control characters.
 * A malformed %-escape or a NUL byte is an error in its field.
 * *out is only meaningful on FORM_OK. */
form_err_t setup_form_parse(const char *body, setup_form_t *out);

/* A message for the setup page ("" for FORM_OK). */
const char *setup_form_error_text(form_err_t e);

#endif
