# SPDX-License-Identifier: GPL-3.0-or-later
# Finds the relative jump tables of switch statements in an eboot (and its bundled modules) and prints every case
# address as an image offset, one per line, for bb-recomp --extra-entries.
#
# Pattern (clang, x86-64):  cmp $N, %idx ; ja/jae default ; ... ; lea T(%rip), %base ;
#                           movslq (%base,%idx,4), %tmp ; add %base, %tmp ; jmp *%tmp
# The table holds N+1 signed 32-bit offsets from T. The lifter resolved only 3 such tables in DS3 and took the rest for
# tail calls or left them "table-like unresolved"; a jump into a case it never made an entry for stops the game.
#
# usage: python3 -I ds3/jumptables.py <game folder> [boot-linked.bin's module offsets: libc=0x4ca0000 fios=0x4da0000]
import os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import imports as I  # noqa: E402


def segments(path):
    f, ph, data = I.load(path)
    out = []
    for i, p in enumerate(ph):
        if p[0] == 1 and i in data:
            off = data[i][0]
            out.append((p[3], f[off:off + p[5]], bool(p[1] & 1)))  # vaddr, file bytes (filesz), executable
    return out


def read(segs, vaddr, n):
    for va, b, _ in segs:
        if va <= vaddr and vaddr + n <= va + len(b):
            return b[vaddr - va:vaddr - va + n]
    return None


def in_code(segs, vaddr):
    return any(x and va <= vaddr < va + len(b) for va, b, x in segs)


def reg(rex_bit, low3):
    return (rex_bit << 3) | low3


def scan(segs):
    found = {}
    stats = dict(jmp=0, pattern=0, bounded=0, unbounded=0, cases=0)
    for va, code, x in segs:
        if not x:
            continue
        # movslq (%base,%idx,4),%tmp: REX.W 63 modrm(mod=00 reg=tmp rm=100) sib(scale=10 idx base)
        for m in re.finditer(rb'[\x48-\x4f]\x63[\x04\x0c\x14\x1c\x24\x2c\x34\x3c][\x80-\xbf]', code):
            p = m.start()
            rex, modrm, sib = code[p], code[p + 2], code[p + 3]
            if sib & 7 == 5:  # base = rbp/r13 with mod 00 means disp32, not this pattern
                continue
            tmp = reg((rex >> 2) & 1, (modrm >> 3) & 7)
            base = reg(rex & 1, sib & 7)
            idx = reg((rex >> 1) & 1, (sib >> 3) & 7)
            q = p + 4
            # add %base,%tmp (01 /r: modrm 11 base tmp) or add %tmp... with REX.W
            if q + 3 > len(code) or code[q] & 0xf8 != 0x48 or code[q + 1] not in (0x01, 0x03):
                continue
            r2, m2 = code[q], code[q + 2]
            if m2 >> 6 != 3:
                continue
            a = reg((r2 >> 2) & 1, (m2 >> 3) & 7); b = reg(r2 & 1, m2 & 7)
            if code[q + 1] == 0x01 and not (a == base and b == tmp):
                continue
            if code[q + 1] == 0x03 and not (a == tmp and b == base):
                continue
            j = q + 3
            # jmp *%tmp: [41] ff e0+r
            if code[j] == 0x41 and code[j + 1] == 0xff and code[j + 2] == 0xe0 + (tmp & 7) and tmp >= 8:
                pass
            elif code[j] == 0xff and code[j + 1] == 0xe0 + (tmp & 7) and tmp < 8:
                pass
            else:
                continue
            stats['pattern'] += 1
            # lea T(%rip),%base within 96 bytes before: REX.W 8d modrm(00 base 101) disp32
            table = None
            for k in range(p - 7, max(p - 96, 0), -1):
                if code[k] & 0xfb == 0x48 and code[k + 1] == 0x8d and code[k + 2] & 0xc7 == 0x05 \
                        and reg((code[k] >> 2) & 1, (code[k + 2] >> 3) & 7) == base:
                    disp = struct.unpack_from('<i', code, k + 3)[0]
                    table = va + k + 7 + disp
                    break
            if table is None:
                continue
            # bound: cmp $N,%idx(32 or 64) then ja (77 rel8 / 0f 87 rel32) within 96 bytes before the load
            count = None
            lo = max(p - 96, 0)
            win = code[lo:p]
            for mm in re.finditer(rb'(?:[\x40-\x4f])?(?:\x83[\xf8-\xff].|\x81[\xf8-\xff]....|\x3d....)(?:\x77|\x0f\x87)', win, re.S):
                s = mm.group(0)
                k = 0
                rexb = 0
                if 0x40 <= s[0] <= 0x4f:
                    rexb = s[0] & 1; k = 1
                if s[k] == 0x3d:
                    r, imm = 0, struct.unpack_from('<I', s, k + 1)[0]
                elif s[k] == 0x83:
                    r, imm = reg(rexb, s[k + 1] & 7), s[k + 2]
                    if imm >= 0x80: continue
                else:
                    r, imm = reg(rexb, s[k + 1] & 7), struct.unpack_from('<I', s, k + 2)[0]
                if r == idx and imm < 4096:
                    count = imm + 1  # keep the nearest match before the load
            if count is not None:
                stats['bounded'] += 1
            else:
                stats['unbounded'] += 1
            # Without a bound, read while the targets stay near the jump (a switch's cases are in its own function) and
            # stop at the first one that does not: past the table's end the "offsets" are other data.
            n = count if count is not None else 512
            near = 0x200000 if count is not None else 0x8000
            jsite = va + j
            for e in range(n):
                raw = read(segs, table + 4 * e, 4)
                if raw is None:
                    break
                target = table + struct.unpack('<i', raw)[0]
                if not in_code(segs, target) or abs(target - jsite) > near:
                    if count is None:
                        break
                    continue
                found[target] = 1
                stats['cases'] += 1
    return found, stats


def main():
    game = sys.argv[1]
    mods = [('eboot.bin', 0), ('sce_module/libc.prx', 0x4ca0000), ('sce_module/libSceFios2.prx', 0x4da0000)]
    out = set()
    for name, base in mods:
        found, st = scan(segments(os.path.join(game, name)))
        print(f'# {name}: {st["pattern"]} table jumps ({st["bounded"]} bounded, {st["unbounded"]} read until a target '
              f'leaves the code), {len(found)} case addresses', file=sys.stderr)
        out |= {base + t for t in found}
    for t in sorted(out):
        print(f'{t:#x}')


if __name__ == '__main__':
    main()
