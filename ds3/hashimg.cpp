// SPDX-License-Identifier: GPL-3.0-or-later
// build: g++ -std=c++20 -O2 -iquote shared/prepare -o hashimg ds3/hashimg.cpp $(ls shared/prepare/*.cpp | grep -v bb_prepare) -lz
// Prints the SHA-256 of eboot.bin's loaded image, the value game_check compares.
#include <cstdio>
#include <cstring>
#include <algorithm>
#include <vector>
#include "io.h"
#include "ps4.h"
#include "hash.h"
int main(int argc, char** argv) {
    for (int i = 1; i < argc; i++) {
        MappedFile f = read_file(argv[i]);
        SelfInfo s = parse_self(f.view());
        std::vector<Phdr> loads;
        for (auto& p : s.ph) if (p.type == 1 || p.type == PT_SCE_RELRO) loads.push_back(p);
        u64 size = 0;
        for (auto& p : loads) size = std::max<u64>(size, p.vaddr + p.memsz);
        std::vector<u8> img(size);
        View elf = view(s.elf);
        for (auto& p : loads) { View src = span(elf, p.offset, p.filesz); std::memcpy(img.data() + p.vaddr, src.p, src.n); }
        std::printf("%s  %s\n", sha256_hex(view(img)).c_str(), argv[i]);
    }
}
