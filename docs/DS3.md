<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Dark Souls III (ds3 branch)

This fork of the Bloodborne Android Rebuild Tool (by ducvd89, https://github.com/ducvd89/Bloodborne-android-rebuild-tool)
is the Rebuild Tool of ds3-native, the Dark Souls III port (title "ds3-native Rebuild Tool"). It is a modified version and not an
official release of that project; it supports Dark Souls III only.

No game files, game images or compiled game code belong in this repository. Everything is built from the user's own dump.

## Supported build

| | |
|---|---|
| Release | DARK SOULS III: The Fire Fades Edition, EU, `EP0700-CUSA07439_00-DARKSOULS3BST000` |
| Version | update **01.03** merged into the game folder (`APP_VER` 01.03, `c_date` 2018-10-10, SDK 4.008) |
| eboot image SHA-256 | `0b1b913d716014f5eab596a5c0ae6b5db1361c53a557575487f27ccd83bb3c1e` |
| Rejected | base 01.00 eboot (`e09944fc...c489c4`), reported as "missing update" |

`libc.prx` and `libSceFios2.prx` are identical in 01.00 and 01.03. They are the same two modules the Bloodborne image links.

## What works so far

- **Game check** (`shared/prepare/game_check.cpp`): Dark Souls III only (title ID, version, image hash, rejected
  images). The PKG step (`src/pkgs.cpp`) and the player/GUI text ask for DS3 01.03.
- **bb-prepare** builds the DS3 image with no DS3-specific code:
  `DARK SOULS III | entry=0xa0 | image=80,346,056 bytes`, 777 imported symbols, 228,614 relocations,
  46 required modules; libc.prx at image +0x4ca0000, libSceFios2.prx at +0x4da0000; 247 native bindings,
  606 imports left to the host runtime, 15,318 `fs:` -> `gs:` patches.
  Bloodborne's module offsets (+0x56e0000, +0x57c0000) appear only in docs: the tool computes them.
- **Shader damage check**: DS3's `dvdroot_ps4/shader/*.dcx` are DCX/DFLT like Bloodborne's, so the same check applies.
- **Scan** (`bb-recomp --boot ... --game-dir ... --scan`): 142,597 FDE functions (eboot 139,431, libc 2,436,
  Fios2 730), 44.8 MB, plus 916 PLT stubs and 2 start entries.
- **Lift base**: `ds3/basecheck.py` finds no `movabs` immediates of DS3 inside the window of the default base
  0x2b00000000 or the fallbacks (0x3d.., 0x47..). This is a byte-pattern estimate; the LLVM lowering's relocated-constant
  count is the real check (docs/NATIVE_CPU.md, "The lift base").

## x86-64 test library (first full compile)

`bb-recomp --boot boot-linked.bin --game-dir <game> --so libbbaot.so --target x86_64 --jobs 2` with LLVM 23.1.3,
2 cores, 7 GB RAM:

| | |
|---|---|
| functions / units | 143,667 (44.8 MB) / 175,542, **lift failures 0** |
| discovery | 152 functions outside every FDE; 1,138 landing pads in 254 functions; setjmp import handled |
| indirect jumps | 15,823: 3 jump tables lowered as switch, 3,637 table-like unresolved (granular entries: 2,304 functions, 29,059 units) |
| relocated constants | 2,355,048 (base 0x2b00000000) |
| unsupported ops | `VPCMPISTRX` in 2 units (3 trap sites): they stop the game if reached |
| output | `libbbaot.so` 257 MB (.text 208 MB), wall time 2,387 s, peak RSS 2.1 GB |

`--game-dir` with an x86_64 `--so` ends with "not an AArch64 library": the json step only applies to the phone build.

## ARM64 phone library

`bb-recomp --boot boot-linked.bin --game-dir <game> --so libbbaot.so --target aarch64 --ndk <ndk> --jobs 2`:
same units and coverage as the x86-64 build (175,542 units, 0 lift failures, the same 2 `VPCMPISTRX` units).
`libbbaot.so` 193 MB (.text 160 MB), wall time 3,177 s, peak RSS 4.95 GB; `libbbaot.json` written
(CUSA07439, 01.03, ABI version 2, image hash f11983fb559dbe48). The phone build needs about 5 GB of RAM at 2 jobs.

The NDK here was a stand-in: the NDK r29 sysroot headers, `sysroot/usr/lib/aarch64-linux-android/30` and
`libclang_rt.builtins-aarch64-android.a` copied from the real NDK, laid out under
`toolchains/llvm/prebuilt/linux-x86_64/`, with `bin/clang` a wrapper that runs LLVM 23's clang with
`--sysroot=<that sysroot>` and `bin/ld.lld` running LLVM 23's lld. A full NDK r29 (`fetch-ndk.sh`) is the normal setup.

## Building with LLVM 23

The LLVM release's CMake files need a static zstd (`-DBB_RECOMP_DEPS_PREFIX=<prefix with libzstd.a>`), and FEX must be
built with that clang: `-DBB_RECOMP_CC=<llvm>/bin/clang -DBB_RECOMP_CXX=<llvm>/bin/clang++` (clang 18 rejects
`__builtin_cpu_supports("sha")` in `src/sha256.cpp`). The phone build also needs NDK r29 (`fetch-ndk.sh`).

## Front-end-only build

`-DBB_RECOMP_LLVM=OFF -DBB_RECOMP_PLAYER=OFF` builds bb-recomp for scan, discovery and census without LLVM. Three
fixes made that build work: `jobsSet`/`shardsSet` declared outside the LLVM block (`src/main.cpp`), the progress hooks
and error sink moved from `bundle.cpp` to `src/progress.cpp`, and `imageHashOfBoot` (the DS3 detection) moved from
`aot_json.cpp` to `src/elf_image.cpp`, which every build compiles.

## Imports (the runtime's to-do list)

779 functions from 43 libraries (`ds3/imports.py`). libc (210) and libSceFios2 (17) are linked into the image.
The rest go to the host runtime: libSceGnmDriver 110, libkernel 81, libSceNet 35, libScePosix 33, PSN libraries
(libSceNp*) about 140, then AvPlayer, Json2, VideoOut, Ajm, SaveData, Voice, Pad, Rtc and smaller ones.

## Next

1. The Android app: a DS3 fork of Bloodborne-Android (runtime, renderer, frontend) that loads this library.
   Test device: AYN Thor (Snapdragon 8 Gen 2, Adreno 740), the device Bloodborne-Android was measured on.
2. Confirm the lift base: the relocated-constant count must be the same with a fallback base (0x3d00000000).
3. `VPCMPISTRX` (SSE4.2 pcmpistri/pcmpistrm, 2 units): lower it, or find the units and check whether they run.
4. Still Bloodborne-specific: the variant/hook tables in `variants/` (Bloodborne patches, Hunter's Atlas, BBSC),
   the binary name `bb-recomp`, and the final product name and branding.
4. Runtime (Bloodborne-Android side): native replacements for the imports above; online libraries can report offline.

## Variant catalog (2026-12-09)

`variants/*.txt` are Bloodborne's patch parts, BBSC and shim hooks: raw addresses and bytes of its code.
The first Windows build of DS3 compiled all 88 shards in 30 minutes on a Ryzen 5 9600X (`--jobs 12`)
and failed one second later in the variant compile (player mode: "the compile failed (code 1)"); a
phone build that finished would have hooked unrelated DS3 instructions. The tool now ignores
`--variants` on the DS3 01.03 image, and the packages ship an empty `variants/` (a `NONE` note, no
`CATALOG_HASH`, so the app never calls a library outdated for its catalog). Player mode writes
`bb-recomp-failed.log` next to the output when the compile fails.
Every player-mode run writes its whole output (console text and errors) to
`<out>/logs/bb-recomp-<date>-<time>.log`; a failed compile adds `logs/bb-recomp-failed.log` with the
statistics file and the game-image step's errors.

## Jump tables in .rodata (2026-12-09)

The first full Windows build took 36 min on a Ryzen 5 9600X (10 jobs): 15,800 CPU-seconds, 93 % codegen, because
2,304 functions were granular (29,286 units, 1.46 million dispatch-switch entries). The lifter found DS3's switch
tables but stopped reading them at the end of the function (Bloodborne's tables sit inline after their function;
DS3's are in the read-only data after all code), so 3,523 of 3,637 table jumps were "weak". With the end of the
function bounding only inline tables: 97 granular functions, 104 weak jumps (101 unbounded, 3 without a lea),
175,786 units (183,244 before; 146,940 without the 27,201 built-in case entries, which stay on until a game run
confirms the switches).

## Entry units lifted again; PC build cache (2026-12-09)

Loading a save stopped at +0xb8ce5c: case 1 of the 11-case switch at +0xb8cccb (table at +0x409b0b4) in the function at
+0xb8c4e0. Its entry unit did not resolve the table (the paths that meet before the jump hide the table's lea at
+0xb8c8b9), the unit at +0xb8c91d did, and the cache of resolved jumps only carries results to later units: the entry unit
lowered the jump as dispatch. An entry unit with an unresolved table-like jump is now lifted again after the other units.

Player mode (the Windows tool) keeps the compiled shards in `<out>/.bbwork` between runs, with `--resume` and a fixed
256 shards (the memory plan only lowers the jobs): a rebuild compiles the shards whose inputs changed. `--fresh` starts over.
