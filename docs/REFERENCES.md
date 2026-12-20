# References

The repositories and online resources that make HotS custom-map development tractable. The ones marked as submodules are checked out by `scripts/setup.sh`; grep them locally rather than browsing GitHub.

---

## Tools

### `thegraydot/mpqcli`: submodule `vendor/mpqcli-src`
- https://github.com/thegraydot/mpqcli
- CLI for extracting and packing MPQ archives (`.stormmap`/`.stormmod`). `setup.sh` builds it into `vendor/mpqcli/` (with `patches/hash-library-macos-endian.patch` on macOS).
- Commands the kit uses: `extract -o <dir> <mpq>`, `create --game starcraft2 <out> <dir>`, `list <mpq>`.

---

## Galaxy / SC2 engine references

### `grum/sc2-dev` (native signatures): submodule `refs/sc2-dev`
- https://github.com/grum/sc2-dev
- Raw `natives.galaxy`: https://raw.githubusercontent.com/grum/sc2-dev/master/Mods/Core.SC2Mod/Base.SC2Data/TriggerLibs/natives.galaxy
- In this kit: `refs/sc2-dev/Mods/Core.SC2Mod/Base.SC2Data/TriggerLibs/natives.galaxy`. The validator reads it.
- This is **the** ground truth for native function signatures. Always verify a native against this before using it.

### SC2Mapster — language overview
- https://sc2mapster.fandom.com/wiki/Language_Overview
- Readable overview of Galaxy syntax and semantics. Skim once, refer back when something doesn't behave like C.

### S2Editor guides — GalaxyScript tutorial
- https://s2editor-guides.readthedocs.io/New_Tutorials/03_Trigger_Editor/058_GalaxyScript/
- The most coherent tutorial-style walkthrough.

### deaod.de — types and operators
- https://deaod.de/GalaxyTypes.txt — exhaustive list of every built-in type, with nullability and operator support.
- https://deaod.de/GalaxyOperators.txt — operator-by-operator type tables.
- Print these. Galaxy will not coerce types for you and the compiler error message is literally "Syntax Error" with no line number.

### Mapster Galaxy API browser
- https://mapster.talv.space/galaxy/reference
- Searchable cross-reference for natives. Good for "what's the function I'm looking for" questions; verify the signature against `natives.galaxy` afterwards.

---

## Heroes of the Storm specific references

### `jamiephan/HeroesOfTheStorm_TryMode2.0`: submodule `refs/HeroesOfTheStorm_TryMode2.0`
- https://github.com/jamiephan/HeroesOfTheStorm_TryMode2.0
- Hosted demo: https://jamiephan.net/HeroesOfTheStorm_TryMode2.0/
- The single most useful reference. A complete, working Galaxy-overlay map (Try Mode 2.0) with every common mechanic implemented: hero spawning, dummy units, ability resets, damage tracking, UI dialogs, persistent banks, hero selection menus, etc.
- **Workflow:** before writing any new Galaxy logic, `grep -rn '<pattern>' refs/HeroesOfTheStorm_TryMode2.0/` to see how TryMode does it. Mimic that approach.
- Caveat: TryMode reimplements some Blizzard lib functions under `Mimic*` namespaces — these names don't exist in stock libGame. Cross-check unfamiliar `libGame_*` / `libCore_*` symbols against the real libs in `refs/HeroesOfTheStorm_Gamedata/mods/heroesdata.stormmod/base.stormdata/triggerlibs/` before using them.

### `jamiephan/HeroesOfTheStorm_Gamedata`: submodule `refs/HeroesOfTheStorm_Gamedata`
- https://github.com/jamiephan/HeroesOfTheStorm_Gamedata
- Every XML data file from the live HotS client, pre-extracted: `HeroData.xml`, `UnitData.xml`, `BehaviorData.xml`, `ActorData.xml`, `EffectData.xml`, `AbilData.xml`, all of them, for every hero and game mode.
- Use it to look up:
  - Hero unit IDs (`HeroFirebat` is Blaze -- many don't match the hero's display name)
  - Behavior IDs for tracking ability uses
  - Effect IDs for damage-source attribution
  - Validator IDs and ability commands
- ~400 MB checked out, but worth it for `grep` speed. Skip it with `scripts/setup.sh --skip-gamedata` if you must; the validator then can't check lib calls.

### `jamiephan/HeroesOfTheStorm_S2MA`: submodule `refs/HeroesOfTheStorm_S2MA` (sparse, fetch maps with `scripts/fetch-base-map.sh`)
- https://github.com/jamiephan/HeroesOfTheStorm_S2MA
- Every `.stormmap` and `.stormmod` from the live game, already extracted (no CASC tool needed). Battlegrounds, Try Mode, every hero's `.stormmod`, every locale.
- Use it to:
  - Pull a base map: `scripts/fetch-base-map.sh "<Map Name>"`, then `BASE_MAP="<Map Name>"` in `map.conf`.
  - Read the base map's `mapscript.galaxy` and lib `.galaxy` files to understand its init flow before patching it.
  - Find which `lib*_gv_*` globals and `lib*_gf_*` functions are real (vs. TryMode mimic-only names).

---
