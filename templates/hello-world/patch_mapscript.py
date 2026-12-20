# Per-map patches to the base map's mapscript.galaxy, applied by
# scripts/build-map.sh after your include + InitLib are injected.
#
# Ready-made recipes live in scripts/recipes.py. The right set is picked
# from the base map, so switching BASE_MAP in map.conf just works.
#
# For anything else, `ms` has (each asserts its marker matches exactly once):
#   ms.sub(old, new)              replace exact text
#   ms.set_global(name, value)    "    name = ...;" -> "    name = value;"
#   ms.disable_line(stmt)         comment out one statement line
#   ms.insert_after(marker, text) insert text after marker
#   ms.text                       the whole script (LF line endings)
#   ms.base_map, ms.is_try_mode   which base we're patching
# Inspect build/<MAP_NAME>/mapscript.galaxy to find more to patch.

import recipes

# Base = Try Me Mode (the default). Flip to strip it down.
TRY_MODE = dict(
    no_ai_heroes=False,    # no AI ally (Anduin) / AI enemy (Arthas)
    minions_off=False,     # no minion waves
    merc_camps_off=False,  # no mercenary camps
    clear_dummies=False,   # remove target/healing dummies + loot banners
)

# Base = any battleground. Everything is off by default; set True to keep it.
BATTLEGROUND = dict(
    towns=False, merc_camps=False, watch_towers=False, tower_ai=False,
    minion_ai=False, talents=False, xp=False, map_mechanic=False,
)


def patch(ms):
    if ms.is_try_mode:
        recipes.try_mode(ms, **TRY_MODE)
    else:
        recipes.battleground_quiet(ms, **BATTLEGROUND)
