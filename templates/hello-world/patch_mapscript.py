# Optional per-map patches to the base map's mapscript.galaxy, applied by
# scripts/build-map.sh after your include + InitLib are injected.
#
# `ms` helpers (each asserts its marker occurs exactly once, so a game
# update that changes the base mapscript fails the build loudly):
#   ms.sub(old, new)              replace exact text
#   ms.set_global(name, value)    "    name = ...;" -> "    name = value;"
#   ms.disable_line(stmt)         comment out one statement line
#   ms.insert_after(marker, text) insert text after marker
#   ms.text                       the whole script (LF line endings)
#
# The recipes below target vanilla "Try Me Mode". Flip a flag to use one.
# Look at build/<MAP_NAME>/mapscript.galaxy to find more things to patch.

CLEAR_AI_HEROES = False   # no AI ally (Anduin) / AI enemy (Arthas)
MINIONS_OFF = False       # no minion waves
MERC_CAMPS_OFF = False    # no mercenary camps
CLEAR_DUMMIES = False     # remove target/healing dummies + loot banners from the neutral space


def patch(ms):
    if CLEAR_AI_HEROES:
        ms.sub('    gv_pLAYER_AI_AllyHero = "Anduin";\n', '    gv_pLAYER_AI_AllyHero = null;\n')
        ms.sub('    gv_pLAYER_AI_EnemyHero = "Arthas";\n', '    gv_pLAYER_AI_EnemyHero = null;\n')

    if MINIONS_OFF:
        # gf_ApplyBankSetting reads this at init and turns minions off.
        ms.sub("    gv_minionOn = true;\n    gv_allyHeroLoaded = true;\n",
               "    gv_minionOn = false;\n    gv_allyHeroLoaded = true;\n")

    if MERC_CAMPS_OFF:
        ms.set_global("libCore_gv_sYSJungleCreepCamps", "false")
        ms.disable_line("TriggerExecute(gt_MercCampSpawnTimerOverride, true, false);")
        ms.disable_line("TriggerEnable(libMapM_gt_JungleCreepCampRespawnTimerExpires, true);")
        ms.disable_line("TriggerExecute(libMapM_gt_StartJungleCampTimers, true, false);")

    if CLEAR_DUMMIES:
        # Disable the dummy triggers so nothing touches the removed units.
        ms.sub("    TriggerExecute(gt_TargetDummyInitialize, true, true);\n",
               "    // [kit] neutral space cleared (was: TriggerExecute(gt_TargetDummyInitialize, true, true);)\n"
               "    TriggerEnable(gt_HealingDummyGetsHealed, false);\n"
               "    TriggerEnable(gt_TargetDummyQuarterlyUpdate, false);\n"
               "    TriggerEnable(gt_TargetDummyTakesDamage, false);\n"
               "    TriggerEnable(gt_TargetDummyResetTimerExpired, false);\n"
               "    TriggerEnable(gt_TargetDummyDies, false);\n"
               "    TriggerEnable(gt_TargetDummyLeavesItsArea, false);\n"
               "    TriggerEnable(gt_TargetDummyHideUITimerExpired, false);\n"
               # Placed-unit ids of the dummies/banners in Try Me Mode's objects file.
               "    UnitRemove(UnitFromId(230));\n"
               "    UnitRemove(UnitFromId(46));\n"
               "    UnitRemove(UnitFromId(137713899));\n"
               "    UnitRemove(UnitFromId(526608876));\n"
               "    UnitRemove(UnitFromId(1692120566));\n"
               "    UnitRemove(UnitFromId(1164356650));\n"
               "    UnitRemove(UnitFromId(1541263325));\n"
               "    UnitRemove(UnitFromId(1690676039));\n")
