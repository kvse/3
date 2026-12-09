// SPDX-License-Identifier: GPL-2.0-or-later
// scripts/game_check.py: the game files the tool accepts (ds3 fork: Bloodborne 1.09 or Dark Souls III 01.03, one exact eboot each).
#pragma once
#include <optional>
#include <string>

struct Problem {
    std::string kind, title, version;
    std::string game;  // ds3 fork: the matched profile's name ("" when no supported title matched)
};
// None for the supported game (or with BB_SKIP_GAME_CHECK=1); image_hash is the SHA-256 of eboot.bin's
// loaded image.
std::optional<Problem> game_problem(const std::string& game, const std::string& image_hash);
std::string game_explain(const Problem& p);
bool game_check_skipped();
// True for the TITLE_IDs of the releases supported (Bloodborne, Dark Souls III); the PKG step of bb-recomp checks them before unpacking.
bool is_supported_title(const std::string& title_id);
// The supported game a TITLE_ID belongs to ("Bloodborne", "Dark Souls III"), or "" for none.
std::string supported_game_name(const std::string& title_id);
