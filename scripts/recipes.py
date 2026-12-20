"""Reusable mapscript patches for a map's patch_mapscript.py.

    import recipes
    def patch(ms):
        if ms.is_try_mode:
            recipes.try_mode(ms, no_ai_heroes=True)
        else:
            recipes.battleground_quiet(ms)

Every edit asserts its marker matches, so a game update that changes a base
mapscript fails the build instead of silently doing nothing.
"""

import re

# --------------------------------------------------------------------------
# Try Me Mode (the default base)
# --------------------------------------------------------------------------

# Placed-unit ids of the target dummies / healing dummy / loot banners in
# Try Me Mode's objects file.
_TRY_MODE_NEUTRAL_UNIT_IDS = (230, 46, 137713899, 526608876, 1692120566,
                              1164356650, 1541263325, 1690676039)


def try_mode(ms, no_ai_heroes=False, minions_off=False, merc_camps_off=False,
             clear_dummies=False):
    """Strip Try Me Mode down. Each option is independent.

    no_ai_heroes    no AI ally (Anduin) / AI enemy (Arthas)
    minions_off     no minion waves
    merc_camps_off  no mercenary camps
    clear_dummies   remove target/healing dummies + loot banners
    """
    assert ms.is_try_mode, "try_mode() recipe used on a base that isn't Try Me Mode"

    if no_ai_heroes:
        ms.sub('    gv_pLAYER_AI_AllyHero = "Anduin";\n', '    gv_pLAYER_AI_AllyHero = null;\n')
        ms.sub('    gv_pLAYER_AI_EnemyHero = "Arthas";\n', '    gv_pLAYER_AI_EnemyHero = null;\n')

    if minions_off:
        # gf_ApplyBankSetting reads this at init and turns minions off.
        ms.sub("    gv_minionOn = true;\n    gv_allyHeroLoaded = true;\n",
               "    gv_minionOn = false;\n    gv_allyHeroLoaded = true;\n")

    if merc_camps_off:
        ms.set_global("libCore_gv_sYSJungleCreepCamps", "false")
        ms.disable_line("TriggerExecute(gt_MercCampSpawnTimerOverride, true, false);")
        ms.disable_line("TriggerEnable(libMapM_gt_JungleCreepCampRespawnTimerExpires, true);")
        ms.disable_line("TriggerExecute(libMapM_gt_StartJungleCampTimers, true, false);")

    if clear_dummies:
        # Disable the dummy triggers so nothing touches the removed units.
        block = ["    // [kit] neutral space cleared (was: TriggerExecute(gt_TargetDummyInitialize, true, true);)"]
        for t in ("gt_HealingDummyGetsHealed", "gt_TargetDummyQuarterlyUpdate",
                  "gt_TargetDummyTakesDamage", "gt_TargetDummyResetTimerExpired",
                  "gt_TargetDummyDies", "gt_TargetDummyLeavesItsArea",
                  "gt_TargetDummyHideUITimerExpired"):
            block.append(f"    TriggerEnable({t}, false);")
        for uid in _TRY_MODE_NEUTRAL_UNIT_IDS:
            block.append(f"    UnitRemove(UnitFromId({uid}));")
        ms.sub("    TriggerExecute(gt_TargetDummyInitialize, true, true);\n",
               "\n".join(block) + "\n")


# --------------------------------------------------------------------------
# Battlegrounds (Cursed Hollow, Blackheart's Bay, Volskaya, ...)
# --------------------------------------------------------------------------

_SYS_FLAGS = ("sYSTowns", "sYSJungleCreepCamps", "sYSJungleWatchTowers",
              "sYSTowerAI", "sYSMinionAI")
_MECHANIC_ADD = re.compile(r"^\s*libMapM_gf_MapMechanicAdd\([^;\n]*\);[ \t]*$", re.M)


def battleground_quiet(ms, towns=False, merc_camps=False, watch_towers=False,
                       tower_ai=False, minion_ai=False, talents=False, xp=False,
                       map_mechanic=False, brawl_mode=True):
    """Turn a battleground's gameplay loop off (everything off by default;
    pass True to keep a system). Works on every standard battleground: they
    all assign the same five libCore_gv_sYS* flags in InitVariables().

    talents=False       no talent-pick pause
    brawl_mode=True     skips most StartingExperience tutorial overlays
    map_mechanic=False  comments out libMapM_gf_MapMechanicAdd(...) where the
                        map has one (12 of 17 battlegrounds). Alterac Pass,
                        Garden of Terror, Hanamura Temple, Silver City and
                        Volskaya Foundry start their mechanic another way;
                        it keeps running there.

    The 30 s pregame wall is NOT removed (see CLAUDE.md "Known open problems").
    """
    assert not ms.is_try_mode, "battleground_quiet() is for battleground bases, use try_mode()"
    keep = dict(zip(_SYS_FLAGS, (towns, merc_camps, watch_towers, tower_ai, minion_ai)))
    for flag, on in keep.items():
        ms.set_global("libCore_gv_" + flag, "true" if on else "false")
    # Not assigned in battleground mapscripts (libCore defaults): insert them.
    ms.insert_after(f"    libCore_gv_sYSMinionAI = {'true' if minion_ai else 'false'};\n",
                    f"    libCore_gv_sYSTalentsOn = {'true' if talents else 'false'};\n"
                    f"    libCore_gv_sYSXPOn = {'true' if xp else 'false'};\n"
                    f"    libCore_gv_sYSIsBrawlGame = {'true' if brawl_mode else 'false'};\n")
    if not map_mechanic:
        hits = _MECHANIC_ADD.findall(ms.text)
        assert len(hits) <= 1, f"expected at most one MapMechanicAdd, found {len(hits)}"
        if hits:
            ms.disable_line(hits[0])
