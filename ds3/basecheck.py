# SPDX-License-Identifier: GPL-3.0-or-later
# Conservative lift-base check: every byte pattern that decodes as movabs r64, imm64 (REX.W + B8+r) in the
# executable segments, counted per candidate base hi<<32 when imm64 lies in [base, base+window).
import re, struct, sys, collections
sys.path.insert(0, __import__('os').path.dirname(__file__))
from imports import load  # noqa
WINDOW = int(sys.argv[1], 16)
imms = collections.Counter()
for path in sys.argv[2:]:
    f, ph, data = load(path)
    for i, p in enumerate(ph):
        if p[0] == 1 and (p[1] & 1) and i in data:
            off = data[i][0]; code = f[off:off + p[5]]
            for m in re.finditer(rb'[\x48-\x4f][\xb8-\xbf]', code):
                if m.end() + 8 <= len(code):
                    v = struct.unpack_from('<Q', code, m.end())[0]
                    if 0 < v >> 32 < 0x80: imms[v] += 1
hist = collections.Counter()
for v, n in imms.items():
    hist[v >> 32] += n * ((v & 0xffffffff) < WINDOW)
for hi in [0x2b, 0x3d, 0x47, 0x4a, 0x51, 0x20, 0x23, 0x26]:
    print('base %#x: %d candidate constants in window' % (hi << 32, hist[hi]))
free = [hex(h) for h in range(1, 0x80) if hist[h] == 0]
print('bases with none:', len(free), 'of 127;', ' '.join(free[:20]), '...')
