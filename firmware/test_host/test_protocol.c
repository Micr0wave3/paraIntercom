#include <stdint.h>
#include <string.h>

#include "minitest.h"
#include "pi_core/protocol.h"

static uint8_t buf[PI_PKT_MAX];

static size_t encode_hello(const char *name, uint8_t on_usb)
{
    pi_msg_t m;
    memset(&m, 0, sizeof m);
    m.type = PI_HELLO;
    m.sender = 0x01020304u;
    strcpy(m.u.hello.name, name);
    m.u.hello.on_usb = on_usb;
    return pi_encode(&m, buf, sizeof buf);
}

static size_t encode_audio(void)
{
    static pi_msg_t m;
    memset(&m, 0, sizeof m);
    m.type = PI_AUDIO;
    m.sender = 0x11223344u;
    m.seq = 17;
    m.u.audio.call_id = 0xBEEF;
    for (int i = 0; i < PI_FRAME_SAMPLES; i++)
        m.u.audio.pcm[i] = (int16_t)(-32768 + i * 205);
    return pi_encode(&m, buf, sizeof buf);
}

TEST(test_hello_roundtrip)
{
    size_t n = encode_hello("Kitchen", 1);
    CHECK_EQ_INT(n, 12 + 1 + 7 + 1);
    pi_msg_t out;
    CHECK_EQ_INT(pi_decode(buf, n, &out), PI_OK);
    CHECK_EQ_INT(out.type, PI_HELLO);
    CHECK_EQ_INT(out.sender, 0x01020304u);
    CHECK_EQ_INT(out.seq, 0);
    CHECK_EQ_STR(out.u.hello.name, "Kitchen");
    CHECK_EQ_INT(out.u.hello.on_usb, 1);
}

TEST(test_hello_15_char_name)
{
    size_t n = encode_hello("Upstairs Office", 0);   /* 15 bytes: the maximum */
    CHECK_EQ_INT(n, 12 + 1 + 15 + 1);
    pi_msg_t out;
    CHECK_EQ_INT(pi_decode(buf, n, &out), PI_OK);
    CHECK_EQ_STR(out.u.hello.name, "Upstairs Office");
    CHECK_EQ_INT(out.u.hello.on_usb, 0);
}

TEST(test_audio_roundtrip)
{
    static pi_msg_t out;
    size_t n = encode_audio();
    CHECK_EQ_INT(n, 12 + 2 + 640);
    CHECK_EQ_INT(pi_decode(buf, n, &out), PI_OK);
    CHECK_EQ_INT(out.type, PI_AUDIO);
    CHECK_EQ_INT(out.sender, 0x11223344u);
    CHECK_EQ_INT(out.seq, 17);
    CHECK_EQ_INT(out.u.audio.call_id, 0xBEEF);
    CHECK_EQ_INT(out.u.audio.pcm[0], -32768);
    CHECK_EQ_INT(out.u.audio.pcm[PI_FRAME_SAMPLES - 1], -32768 + 319 * 205);
    for (int i = 0; i < PI_FRAME_SAMPLES; i++)
        CHECK_EQ_INT(out.u.audio.pcm[i], -32768 + i * 205);
}

TEST(test_call_messages_roundtrip)
{
    const pi_type_t types[] = {PI_CALL_ACK, PI_CALL_END, PI_BUSY};
    pi_msg_t m, out;
    memset(&m, 0, sizeof m);
    m.type = PI_CALL_START;
    m.sender = 7;
    m.u.call_start.target = PI_ID_EVERYONE;
    m.u.call_start.call_id = 0x1234;
    size_t n = pi_encode(&m, buf, sizeof buf);
    CHECK_EQ_INT(n, 12 + 6);
    CHECK_EQ_INT(pi_decode(buf, n, &out), PI_OK);
    CHECK_EQ_INT(out.u.call_start.target, PI_ID_EVERYONE);
    CHECK_EQ_INT(out.u.call_start.call_id, 0x1234);
    for (int i = 0; i < 3; i++) {
        memset(&m, 0, sizeof m);
        m.type = types[i];
        m.sender = 9;
        m.u.call.call_id = (uint16_t)(0xA000 + i);
        n = pi_encode(&m, buf, sizeof buf);
        CHECK_EQ_INT(n, 12 + 2);
        CHECK_EQ_INT(pi_decode(buf, n, &out), PI_OK);
        CHECK_EQ_INT(out.type, types[i]);
        CHECK_EQ_INT(out.u.call.call_id, 0xA000 + i);
    }
}

TEST(test_header_bytes)
{
    size_t n = encode_audio();
    const uint8_t head[] = {0x50, 0x49, 0x01, 0x04, 0x44, 0x33, 0x22, 0x11,
                            17, 0, 0x82, 0x02 /* payload 642 */, 0xEF, 0xBE};
    CHECK_EQ_INT(n, 654);
    CHECK_MEM(buf, head, sizeof head);
    CHECK_EQ_INT(buf[14], 0x00);    /* pcm[0] = -32768 = 0x8000, little-endian */
    CHECK_EQ_INT(buf[15], 0x80);
}

TEST(test_non_audio_sends_seq_0)
{
    pi_msg_t m;
    memset(&m, 0, sizeof m);
    m.type = PI_CALL_END;
    m.seq = 99;
    m.u.call.call_id = 1;
    CHECK_EQ_INT(pi_encode(&m, buf, sizeof buf), 14);
    CHECK_EQ_INT(buf[8], 0);
    CHECK_EQ_INT(buf[9], 0);
}

TEST(test_reject_bad_magic)
{
    pi_msg_t out;
    size_t n = encode_hello("Kitchen", 1);
    buf[0] = 'X';
    CHECK_EQ_INT(pi_decode(buf, n, &out), PI_E_MAGIC);
    buf[0] = 'P';
    buf[1] = 'J';
    CHECK_EQ_INT(pi_decode(buf, n, &out), PI_E_MAGIC);
}

TEST(test_reject_version_2)
{
    pi_msg_t out;
    size_t n = encode_hello("Kitchen", 1);
    buf[2] = 2;
    CHECK_EQ_INT(pi_decode(buf, n, &out), PI_E_VERSION);
}

TEST(test_reject_unknown_type_7)
{
    pi_msg_t out;
    size_t n = encode_hello("Kitchen", 1);
    buf[3] = 7;
    CHECK_EQ_INT(pi_decode(buf, n, &out), PI_E_TYPE);
    buf[3] = 0;
    CHECK_EQ_INT(pi_decode(buf, n, &out), PI_E_TYPE);
}

TEST(test_reject_truncated)
{
    static pi_msg_t out;
    size_t n = encode_audio();
    for (size_t len = 0; len < n; len++) {
        pi_err_t e = pi_decode(buf, len, &out);
        CHECK(e == PI_E_SHORT || e == PI_E_LEN);
    }
}

TEST(test_reject_payload_len_mismatch)
{
    pi_msg_t m, out;
    memset(&m, 0, sizeof m);
    m.type = PI_CALL_START;
    m.u.call_start.call_id = 5;
    size_t n = pi_encode(&m, buf, sizeof buf);    /* 18 bytes, payload 6 */
    buf[10] = 5;
    CHECK_EQ_INT(pi_decode(buf, n, &out), PI_E_LEN);    /* says 5, carries 6 */
    buf[10] = 7;
    CHECK_EQ_INT(pi_decode(buf, n, &out), PI_E_LEN);    /* says 7, carries 6 */
    buf[10] = 6;
    CHECK_EQ_INT(pi_decode(buf, n + 1, &out), PI_E_LEN);  /* trailing byte */
    /* consistent lengths, wrong size for the type: ACK with a 3-byte payload */
    buf[3] = PI_CALL_ACK;
    buf[10] = 3;
    CHECK_EQ_INT(pi_decode(buf, 15, &out), PI_E_LEN);
    /* HELLO whose name_len disagrees with its payload length */
    n = encode_hello("Kitchen", 1);
    buf[12] = 6;
    CHECK_EQ_INT(pi_decode(buf, n, &out), PI_E_LEN);
}

TEST(test_reject_name_len_0_and_16)
{
    pi_msg_t out;
    const uint8_t empty[] = {'P', 'I', 1, PI_HELLO, 0, 0, 0, 0, 0, 0, 2, 0, 0, 1};
    CHECK_EQ_INT(pi_decode(empty, sizeof empty, &out), PI_E_NAME);
    uint8_t longer[12 + 1 + 16 + 1] = {'P', 'I', 1, PI_HELLO, 0, 0, 0, 0, 0, 0, 18, 0, 16};
    memset(longer + 13, 'a', 16);
    longer[29] = 1;
    CHECK_EQ_INT(pi_decode(longer, sizeof longer, &out), PI_E_NAME);
    /* a NUL inside the name would silently shorten it */
    size_t n = encode_hello("Kitchen", 1);
    buf[15] = 0;
    CHECK_EQ_INT(pi_decode(buf, n, &out), PI_E_NAME);
    /* and the encoder refuses names it could not send */
    CHECK_EQ_INT(encode_hello("", 1), 0);
}

TEST(test_encode_cap_too_small_returns_0)
{
    pi_msg_t m;
    memset(&m, 0, sizeof m);
    m.type = PI_HELLO;
    strcpy(m.u.hello.name, "Kitchen");
    CHECK_EQ_INT(pi_encode(&m, buf, 20), 0);
    CHECK_EQ_INT(pi_encode(&m, buf, 21), 21);
    m.type = (pi_type_t)7;
    CHECK_EQ_INT(pi_encode(&m, buf, sizeof buf), 0);
    CHECK_EQ_INT(encode_audio(), 654);
    static pi_msg_t a;
    memset(&a, 0, sizeof a);
    a.type = PI_AUDIO;
    CHECK_EQ_INT(pi_encode(&a, buf, 653), 0);
}

int main(void)
{
    RUN(test_hello_roundtrip);
    RUN(test_hello_15_char_name);
    RUN(test_audio_roundtrip);
    RUN(test_call_messages_roundtrip);
    RUN(test_header_bytes);
    RUN(test_non_audio_sends_seq_0);
    RUN(test_reject_bad_magic);
    RUN(test_reject_version_2);
    RUN(test_reject_unknown_type_7);
    RUN(test_reject_truncated);
    RUN(test_reject_payload_len_mismatch);
    RUN(test_reject_name_len_0_and_16);
    RUN(test_encode_cap_too_small_returns_0);
    return minitest_done();
}
