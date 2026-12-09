// SPDX-License-Identifier: MIT
// ds3-native: the intermediate result of PCMPISTRI/PCMPISTRM (implicit-length packed string compare, SSE4.2), for the
// lowering of FEX's IR op VPCMPISTRX (src/lower_vector.cpp). Written from the instruction's definition in the Intel SDM
// (Vol. 2B, "PCMPISTRI", and 4.1 "Imm8 Control Byte Operation for PCMPESTRI / PCMPESTRM / PCMPISTRI / PCMPISTRM").
//
// The value returned is what the IR op defines (FEXCore IR.json, VPCMPISTRX): IntRes2 in bits 0-15 and the status
// flags in bits 28-31 as [SF ZF CF OF] (bit 31 .. bit 28); the IR derives ECX/XMM0 and RFLAGS from it.
//
// a is the first source (xmm1: the "set" or pattern), b the second (xmm2/m128: the string being scanned).
#include <stdint.h>

static int bbr_pcmpstr_elem(const uint64_t v[2], int i, unsigned control) {
    const unsigned char* bytes = (const unsigned char*)v;
    switch (control & 3) {
    case 0: return bytes[i];                                    // unsigned bytes
    case 1: return (uint16_t)(bytes[2 * i] | bytes[2 * i + 1] << 8);  // unsigned words
    case 2: return (int8_t)bytes[i];                            // signed bytes
    default: return (int16_t)(uint16_t)(bytes[2 * i] | bytes[2 * i + 1] << 8);  // signed words
    }
}

// Implicit length: the index of the first zero element, or the element count when there is none.
static int bbr_pcmpstr_length(const uint64_t v[2], unsigned control, int count) {
    for (int i = 0; i < count; ++i)
        if (bbr_pcmpstr_elem(v, i, control & 1) == 0) return i;
    return count;
}

__attribute__((visibility("hidden"))) uint64_t bbr_pcmpistrx(uint64_t a_lo, uint64_t a_hi, uint64_t b_lo, uint64_t b_hi,
                                                             uint64_t control_in) {
    const unsigned control = (unsigned)control_in & 0xff;
    const uint64_t a[2] = {a_lo, a_hi}, b[2] = {b_lo, b_hi};
    const int count = (control & 1) ? 8 : 16;
    const int len_a = bbr_pcmpstr_length(a, control, count), len_b = bbr_pcmpstr_length(b, control, count);
    uint32_t res1 = 0;
    switch ((control >> 2) & 3) {
    case 0:  // equal any: b[j] is one of a's valid elements
        for (int j = 0; j < len_b; ++j)
            for (int i = 0; i < len_a; ++i)
                if (bbr_pcmpstr_elem(b, j, control) == bbr_pcmpstr_elem(a, i, control)) { res1 |= 1u << j; break; }
        break;
    case 1:  // ranges: a holds pairs [low, high]; b[j] falls in one of them
        for (int j = 0; j < len_b; ++j) {
            const int x = bbr_pcmpstr_elem(b, j, control);
            for (int i = 0; i + 1 < len_a; i += 2)
                if (bbr_pcmpstr_elem(a, i, control) <= x && x <= bbr_pcmpstr_elem(a, i + 1, control)) { res1 |= 1u << j; break; }
        }
        break;
    case 2:  // equal each: element-wise equality; past both ends true, past one end false
        for (int j = 0; j < count; ++j) {
            const int va = j < len_a, vb = j < len_b;
            if (va && vb ? bbr_pcmpstr_elem(a, j, control) == bbr_pcmpstr_elem(b, j, control) : !va && !vb) res1 |= 1u << j;
        }
        break;
    default:  // equal ordered: a (as a substring) starts at b[j]; past a's end matches, past b's end does not
        for (int j = 0; j < count; ++j) {
            int match = 1;
            for (int k = 0; j + k < count && match; ++k) {
                if (k >= len_a) break;
                if (j + k >= len_b) { match = 0; break; }
                if (bbr_pcmpstr_elem(a, k, control) != bbr_pcmpstr_elem(b, j + k, control)) match = 0;
            }
            if (match) res1 |= 1u << j;
        }
        break;
    }
    const uint32_t all = (count == 16) ? 0xffffu : 0xffu;
    uint32_t res2 = res1;
    switch ((control >> 4) & 3) {
    case 1: res2 = res1 ^ all; break;                                     // negative polarity
    case 3: res2 = res1 ^ (len_b >= 32 ? all : ((1u << len_b) - 1)); break;  // negative, masked to b's valid elements
    default: break;                                                       // positive (masked or not)
    }
    res2 &= all;
    uint32_t flags = 0;                       // [SF ZF CF OF]
    if (len_a < count) flags |= 8;            // SF: a has a zero element
    if (len_b < count) flags |= 4;            // ZF: b has a zero element
    if (res2) flags |= 2;                     // CF: IntRes2 is not zero
    if (res2 & 1) flags |= 1;                 // OF: IntRes2[0]
    return (uint64_t)(res2 | flags << 28);
}
