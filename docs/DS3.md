<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Dark Souls III (ds3 branch)

This fork of the Bloodborne Android Rebuild Tool (by ducvd89, https://github.com/ducvd89/Bloodborne-android-rebuild-tool)
is being adapted to Dark Souls III. It is a modified version and not an official release of that project.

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

- **Game check** (`shared/prepare/game_check.cpp`): one profile per game (title IDs, version, image hash, rejected
  images). Bloodborne's profile is unchanged.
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

## Front-end-only build

`-DBB_RECOMP_LLVM=OFF -DBB_RECOMP_PLAYER=OFF` builds bb-recomp for scan, discovery and census without LLVM. Two fixes
made that build link: `jobsSet`/`shardsSet` declared outside the LLVM block (`src/main.cpp`), and the progress hooks
and error sink moved from `bundle.cpp` to `src/progress.cpp`.

## Imports (the runtime's to-do list)

779 functions from 43 libraries (`ds3/imports.py`). libc (210) and libSceFios2 (17) are linked into the image.
The rest go to the host runtime: libSceGnmDriver 110, libkernel 81, libSceNet 35, libScePosix 33, PSN libraries
(libSceNp*) about 140, then AvPlayer, Json2, VideoOut, Ajm, SaveData, Voice, Pad, Rtc and smaller ones.

## Next

1. Full build with LLVM 23 (`fetch-deps.sh`): census, then `--so` for x86_64 (PC test build) and aarch64.
2. Confirm the relocated-constant count for the lift base.
3. Still Bloodborne-specific: player-mode text (`src/player.cpp`, `src/gui.cpp`), the PKG step's expected folder
   name, the variant/hook tables in `variants/` (Bloodborne patches, Hunter's Atlas, BBSC), and the name and branding
   (ADDITIONAL_TERMS.md requires a different name for a modified version that is redistributed).
4. Runtime (Bloodborne-Android side): native replacements for the imports above; online libraries can report offline.
