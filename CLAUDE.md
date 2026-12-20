# CLAUDE.md

Guidance for Claude Code (and other coding agents -- `AGENTS.md` is a symlink to this file) working in this repository.

---

## What this repo is

A kit for building **single-player custom maps for Heroes of the Storm**: Galaxy script + XML overlays layered on top of a stock map and repacked as an MPQ that the game loads in place of Try Mode.

- `scripts/` -- the pipeline (setup, scaffold, build, validate, deploy) and `recipes.py` (base-map patches).
- `templates/hello-world/` -- the minimal map every new map is copied from.
- `maps/` -- the user's own maps. **Gitignored**; they are not part of the kit.
- `refs/` -- reference repos as git submodules. Grep them; don't guess.
- `vendor/mpqcli-src/` -- MPQ tool, built by `scripts/setup.sh` into `vendor/mpqcli/`.
- `build/` -- all intermediate artefacts and built `.stormmap`s. **Never use /tmp** -- it gets wiped and cached state is lost.

There is **no offline Galaxy compiler**. Every Galaxy change needs the game to load the map to test it. The validator and the symlink deploy exist because that loop is slow. When something can be checked before launching, check it.

---

## Quick reference

| Task | Command |
|---|---|
| First-time setup | `scripts/setup.sh` (submodules, builds mpqcli, fetches Try Me Mode, writes `local.env`) |
| New map | `scripts/new-map.sh <kebab-name> [--prefix libXX] [--base "Map Name"]` |
| Build + deploy | `scripts/build-map.sh maps/<name>` (`--no-deploy` to only build) |
| Validate only | `GALAXY_OVERLAY_BASE=maps/<name>/overlay/base.stormdata python3 scripts/galaxy_validate.py` (build-map passes extra lib signatures too) |
| Use another base map | `scripts/new-map.sh <name> --base "Cursed Hollow"`, or set `BASE_MAP` in `map.conf` and `scripts/fetch-base-map.sh "<Map>"` (`--list` shows all) |
| Restore vanilla Try Mode | `scripts/undeploy.sh` |
| Non-ASCII audit | `LC_ALL=C grep -rnE $'[\x80-\xff]' maps/<name>/` |

### Paths

| Purpose | Path |
|---|---|
| HotS install | `$HOTS_INSTALL` from `local.env` (gitignored; created by setup) |
| Deploy target | `$HOTS_INSTALL/maps/heroes/singleplayermaps/(10)trymemode.stormmap` -- symlink to `build/<MAP_NAME>.stormmap` |
| mpqcli | `vendor/mpqcli/mpqcli`. MPQ listings use backslash paths (`base.stormdata\Foo.galaxy`). |
| Base maps | `refs/HeroesOfTheStorm_S2MA/maps/<Name>.stormmap` (sparse; fetch on demand) |
| Engine natives (ground truth) | `refs/sc2-dev/Mods/Core.SC2Mod/Base.SC2Data/TriggerLibs/natives.galaxy` |
| Real HotS trigger libs | `refs/HeroesOfTheStorm_Gamedata/mods/heroesdata.stormmod/base.stormdata/triggerlibs/` |
| Hero/ability/behavior XML | `refs/HeroesOfTheStorm_Gamedata/mods/heroesdata.stormmod/base.stormdata/gamedata/` and `.../heromods/<hero>.stormmod/` |
| Working Galaxy examples | `refs/HeroesOfTheStorm_TryMode2.0/(10)trymemode.stormmap/base.stormdata/` |
| HotS logs | `~/Documents/Heroes of the Storm/GameLogs/` -- graphics + hard crashes only; **no Galaxy script errors** |

### Map layout

```
maps/<name>/
    map.conf               MAP_NAME, BASE_MAP, LIB_INCLUDE, LIB_PREFIX (bash syntax)
    patch_mapscript.py     optional patch(ms) hook for the base mapscript.galaxy
    overlay/               copied over the extracted base map before repack
        base.stormdata/
            <LIB_INCLUDE>.galaxy     entry file (included by mapscript)
            <LIB_INCLUDE>_h.galaxy   constants, globals, forward declarations
            GameData/*.xml           optional data overrides
```

`build-map.sh` injects `include "<LIB_INCLUDE>"` after the base mapscript's last include and `<LIB_PREFIX>_InitLib();` after the last `lib*_InitLib();` in `InitLibs()`. Everything else about the base map is changed in `patch_mapscript.py`, through `ms.sub` / `ms.set_global` / `ms.disable_line` / `ms.insert_after`. Each of these asserts its marker matches exactly once, so a game update that moves things fails the build loudly. Ready-made recipes for Try Me Mode and for every battleground live in `scripts/recipes.py`. The template's hook picks the right one from the base, so changing `BASE_MAP` is all it takes to switch (see "Base maps").

---

## Working rules for agents

- **Grep the refs before writing any native, lib call, unit ID, ability ID or behavior ID.** Don't curl the GitHub API for lookups: the submodules are local. If `refs/HeroesOfTheStorm_Gamedata` is empty, run `scripts/setup.sh`.
- **Hero unit IDs can be dev codenames.** Blaze is `HeroFirebat` (dash: `FirebatJetPropulsion`). Before spawning a hero, grep `refs/HeroesOfTheStorm_Gamedata` for `id="Hero<Name>"`. A wrong ID makes unit-create return null silently.
- **Make small changes.** One logical change per build. See "Bisection workflow": when a batch of changes passes the validator but won't load, you're stuck bisecting at a minute or more per step.
- **The base map's Galaxy is not your code.** Read it, don't rewrite it. Change its behavior only through targeted `patch_mapscript.py` edits plus your own include. Never replace the whole mapscript.
- **Don't restart the game between rebuilds.** With the symlink deploy, the user just leaves Try Mode and enters it again, and the new build loads. Only (re)launch when the client isn't running.
- **The user tests, you build.** After `build-map.sh` succeeds, tell the user what to look for in-game and wait for the result. "Map loaded / didn't load / all UI, no 3D world" is the main debug signal.
- **Prefer real game systems over simulations.** Use real towers, minions, heroes and abilities and score off real damage/heal/behavior events. Don't build fake projectiles with manual collision: they don't train what the player actually faces.
- **Damage at level N lands ~4% under the wiki's level-N value** when the level is set with `UnitXPSetCurrentXP(u, "HeroDummyVeterancy", libCore_gf_GetTotalXPForLevel(N))`. XP exactly at the threshold still counts as level N-1. Add `+ 1.0` XP, and leave 5-10% margin on HP thresholds sized against ability damage.
- **Behavior events:** for timed buffs use `c_unitBehaviorChangeCreate` / `c_unitBehaviorChangeDestroy`, not `...Activate` / `...Deactivate` (those are for permanent behaviors toggling).

---

## Galaxy script reference

Galaxy is a C-like scripting language. It is **strict, has no useful error messages, and the only feedback signal at runtime is "did the map load"**. Treat these references as load-bearing:

- **Native signatures (ground truth):** [grum/sc2-dev `natives.galaxy`](https://raw.githubusercontent.com/grum/sc2-dev/master/Mods/Core.SC2Mod/Base.SC2Data/TriggerLibs/natives.galaxy) — checked out at `refs/sc2-dev/Mods/Core.SC2Mod/Base.SC2Data/TriggerLibs/natives.galaxy`. Use this to verify any native call's signature before writing it.
- **Language overview:** [SC2Mapster Language Overview](https://sc2mapster.fandom.com/wiki/Language_Overview)
- **Trigger Editor / GalaxyScript tutorial:** https://s2editor-guides.readthedocs.io/New_Tutorials/03_Trigger_Editor/058_GalaxyScript/
- **Types and operators (community refs):** https://deaod.de/GalaxyTypes.txt , https://deaod.de/GalaxyOperators.txt
- **API browser:** https://mapster.talv.space/galaxy/reference
- **TryMode 2.0 source (working Galaxy examples):** https://github.com/jamiephan/HeroesOfTheStorm_TryMode2.0 — source is in `refs/HeroesOfTheStorm_TryMode2.0/(10)trymemode.stormmap/base.stormdata/`; grep it for any pattern before inventing your own. **Caveat:** its `ModuleMimicLibs/` re-implements some lib names that do NOT exist in the real libs (see the gotcha table) -- verify lib calls against `refs/HeroesOfTheStorm_Gamedata/.../triggerlibs/` too
- **HotS game data:** https://github.com/jamiephan/HeroesOfTheStorm_Gamedata
- **All HotS map files (`.stormmap` / `.stormmod`):** https://github.com/jamiephan/HeroesOfTheStorm_S2MA — pre-extracted, no CASC tool needed

### Language model (from the official spec)

Galaxy is **JIT-compiled at map load** into VM code interpreted by SC2's Galaxy VM. Architectural facts that affect everything else:

- **Harvard architecture:** code and global heap have separate memory spaces, each with its own memory limit. Large global arrays compete with code size; both are bounded.
- **Single-threaded execution:** only one thread runs at a time, and it runs until its root method returns or blocks. No preemption — long-running loops freeze the game.
- **Syntactically based on the original (K&R-era) C spec.** Many modern-C conveniences are absent (see "What Galaxy lacks" below).
- **Compiler error output is literally `Syntax Error` with no line number.** This is documented behavior, not a tooling defect — and the reason "did the map load" is our only signal.
- **Strings, timers, points, regions, playergroups, banks, etc. are garbage-collected** by reference counting; non-argument local refs get their counters decremented at function return. No manual free.

### Native type taxonomy

Full set of built-in types (from deaod.de's Galaxy types reference). All are distinct; **Galaxy does not auto-coerce between them** except `int → fixed` and `null → <any nullable reference type>`.

| Type | Nullable | Notes |
|---|---|---|
| `bool` | no | `true`/`false`/`yes`/`no`/`1`/`0`. `if`/`while` require this — NOT int. |
| `byte` | no | 0–255. Mixing `byte` with `int` in bitwise ops is illegal — same-width only. Unary ops do NOT promote `byte → int`. |
| `int` | no | -2³¹ to 2³¹-1. |
| `fixed` | no | Real. **Range only -2¹⁹ to 2¹⁹ (~524k), ~3–4 decimal digits accuracy.** Easy to overflow during multiplications. No `real`/`float` type exists. |
| `string` | yes | GC'd. `+` concatenates. |
| `text` | yes | Localizable text with markup. `+` concatenates. |
| `point` | yes | x/y/z/facing. **`+` and `-` ignore facing and height** — they reset to default. No `*` / `/`. |
| `color` | no | Use `ColorWithAlpha(r,g,b,a)` for dialogs — `Color(r,g,b)` returns a different type. |
| `unit` | yes | NOT a `unitref`. |
| `unitref` | yes | What `TriggerAddEventUnit*` and friends require. Build with `UnitRefFromUnit(u)` or `UnitRefFromVariable("globalName")`. |
| `unitgroup`, `unitfilter` | yes | |
| `trigger` | yes | |
| `timer`, `region`, `playergroup` | yes | |
| `bank` | yes | `BankLastCreated()` returns this, NOT `int`. |
| `abilcmd`, `actor`, `actorscope`, `aifilter`, `camerainfo`, `doodad`, `marker`, `order`, `revealer`, `sound`, `soundlink`, `transmissionsource`, `wave`, `waveinfo`, `wavetarget` | various | Look up natives in `natives.galaxy` (see above) before using. |
| `void` | — | **Cannot be a variable or parameter type.** Return-only. |
| `char`, `handle` | yes | Unused by Blizzard — don't bother. |

Template-like references (the only way to pass structs/arrays to functions, since Galaxy has no pointers and no bulk-copy):

- `structref<TYPE>` — reference to a struct of type `TYPE`
- `arrayref<ARRAYTYPE>` — reference to an array. `ARRAYTYPE` must be a `typedef`'d name (you can't inline the array type).
- `funcref<PROTOTYPE>` — function pointer matching `PROTOTYPE`

### Operator reference

Operators are strictly typed. From deaod.de's operators reference:

| Op | Accepted operand types |
|---|---|
| `+` | byte, int, fixed, string, text, point |
| `-` | byte, int, fixed, point |
| `*` `/` `%` | byte, int, fixed |
| `&` `\|` `^` `<<` `>>` `~` | byte, int — **same-width operands only** |
| `&&` `\|\|` `!` | bool |
| `==` `!=` | byte, int, fixed, bool, string, point, abilcmd, unitfilter, unitref, color |
| `<` `<=` `>=` `>` | byte, int, fixed |

Assignment ops `+= -= *= /= %= &= |= ^= <<= >>=` exist syntactically and match their binary forms — but in practice `*=` and `/=` misbehave on `fixed` (see gotchas). No `++` or `--`.

Precedence (highest first; same row = left-to-right):

```
()              (highest)
* / %
+ -
<< >>
&
^
|
< <= >= >
== !=
&&
||              (lowest)
```

Unary `+ - ~ !` bind tighter than any binary operator.

### Control flow syntax

- **`if (bool)` — condition must be `bool`, not int.** Code block `{ ... }` is **mandatory**; no single-statement inline form. `else if` and `else` likewise require blocks.
- **`while (bool) { ... }`** — same rules. `break;` and `continue;` work inside.
- **`for (init; cond; step) { ... }`** exists, but locals can't be declared in `init` (see "locals at top of function"). Pattern: declare `int i;` at top, then `for (i = 0; i < N; i += 1) { ... }`. `init` may be empty: `for (; i < 10; i += 1) { ... }`.

### Struct, typedef, include

```galaxy
struct point2d {
    int x;
    int y;
};                            // trailing semicolon REQUIRED

typedef int flag_t;            // alias an int
typedef int[50] storage_t;     // alias a fixed-size array — needed before using arrayref<storage_t>
typedef funcref<stuff_t> doer_t;

include "Folder/File";         // NO .galaxy extension, trailing semicolon
                               // physically inserts the file's text at this point
```

`static` on a function = file-local visibility (not callable from other files). Without `static`, a function is visible across all included files without re-declaration.

### What Galaxy lacks (don't assume these exist)

- **No `new`/`malloc`** — no dynamic allocation. All arrays need a `const` size at declaration.
- **No pointers** — removed in patch 9. Use `structref`/`arrayref`/`funcref` to pass aggregates to functions.
- **No bulk copy** — `a = b;` does not copy a struct or array contents. Copy fields one at a time.
- **No type casting** — conversions only via natives (`IntToString`, `FixedToInt`, `StringToText`, etc.).
- **No floating-point `real`** — only `fixed`, and remember its narrow range/precision.
- **No 16-bit or unsigned integer types.**
- **No `/* ... */` comments.** `//` only.
- **No standard C library** — no `printf`, no `strlen`, etc. Everything goes through Blizzard natives.
- **No direct field access on native types** — `PointGetX(p)`, not `p.x`. Struct fields are the only `.` you'll write.
- **No vector/matrix math** built in — only `DistanceBetweenPoints` and `AngleBetweenPoints`. Trig natives DO exist (`Sin`/`Cos`/`Tan`/`ASin`/`ACos`/`ATan`/`ATan2`) — check `natives.galaxy` to confirm signatures before use.
- **Single-pass compilation** — calling a function before its definition requires a forward declaration (we keep ours in `_h.galaxy`).
- **Line length < 2048 characters.**

### Galaxy gotchas (each one cost a session to find)

**Language-level**

- **All local declarations must be at the top of the function**, before any statement. `int a; a = 5; int b;` will fail to compile.
- **Globals can only be initialised with simple literals** at declaration. `int a = 5;` is fine; `int a = 5 + 5;` or `timer t = TimerCreate();` at global scope will fail. Do all non-trivial init in `InitVariables()`.
- **Single-pass compilation.** Functions that are called before their definition need a forward declaration. We put all forward decls in the `_h.galaxy` header.
- **Array sizes must be `const`**, but the expression can include `+ N` (e.g. `point[libMM_NUM_NODES + 1]`).
- **Array declaration syntax is `Type[N] varname;` -- NOT C-style `Type varname[N];`.** Same applies to function parameters and struct fields. Wrong syntax compiles silently then crashes load with "all UI, no 3D" symptom. Cost a long bisect to find. Example: `unit[5] libMM_gv_units;` (correct) vs `unit libMM_gv_units[5];` (wrong, looks fine but kills load). Validator does NOT catch this.
- No `++` operator. Use `+= 1`.
- No `*=`/`/=` for `fixed`. Use `x = x * y;`.
- No multi-line `/* */` comments. Only `//`.
- Lines must be < 2048 characters.
- `continue;` works inside `while` loops. So does `break;`.
- **ASCII-only ANYWHERE in Galaxy source files, including `//` comments.** Non-ASCII characters (em dash `--`, smart quotes, etc.) crash the script at load with the "all UI / no 3D" symptom. Use `--`, `'`, `"` instead. Validator does NOT catch this -- strings look fine to it. Hit this twice now: first inside `StringToText("...")`, second inside a `//` comment. Both crash the same way. Audit non-ASCII before any build: `grep -rnP "[^\x00-\x7F]" path/to/overlay/`.

**The dead-code crash (load-bearing rule)**

Functions that contain assignment statements (e.g. `lv_x = 5;` or `lv_p = Point(0, 0);`) **must be reachable through a registered trigger handler in the call graph**, or the script fails to compile with the "all UI, no 3D world" symptom.

- Empty function bodies: OK whether called or not.
- Local declarations alone (`int lv_x;`): OK whether called or not.
- Function-call statements (e.g. `UIDisplayMessage(...)`): OK whether called or not.
- **Assignment statements: ONLY OK if the function is reachable from a real trigger handler.**

Galaxy seems to do reachability analysis through direct function calls but NOT through `TriggerAddEventTimer` / `TriggerAddEventUnitDied` registrations. So a handler registered only via a timer event is treated as dead, and assignments inside it crash the map.

**Fix:** call the function explicitly from a known-reachable place (e.g. `OnChatStart`) at least once, even if as a no-op call. That forces it into the live call graph.

**Type system**

- `unit`, `unitref`, `trigger`, `timer`, `point`, `region`, `playergroup`, `dialog`, `bank` are all distinct types. Galaxy does NOT auto-coerce between them.
- **`unit` ≠ `unitref`.** Many trigger registrations need a `unitref`. Use `UnitRefFromUnit(unit)` to convert, or `UnitRefFromVariable("globalNameString")` to bind to whatever a global currently holds (this is how TryMode does "fires when whatever's in this variable dies").
- Dialog colours need `ColorWithAlpha(r, g, b, a)`, not `Color(r, g, b)`. Different return type.
- `BankLastCreated()` returns `bank`, not `int`. Wrong assignment crashes.

**Function name gotchas (each is a confirmed real bug we hit)**

| ❌ Wrong | ✓ Right |
|---|---|
| `c_allianceIdEnemy` | doesn't exist. Valid alliance IDs: `Chat`, `Control`, `GiveHelp`, `Power`, `SeekHelp`, `Vision`. For enemy relationship, use teams/players, not alliance flags. |
| `c_unitCreateIgnorePlacement` with `libNtve_gf_CreateUnitsWithDefaultFacing` | use `0` instead (third arg). The constant works with `libNtve_gf_CreateUnitsAtPoint2`, not Default-Facing. |
| `libGame_gv_openTheGatesTimer` / `libGame_gt_AnnounceCountdown` | Mimic-only names from TryMode's reimplementation; don't exist in real libGame. |
| `libCore_gv_bALOpenTheGatesDelay` | Same — Mimic-only. |
| `TriggerAddEventUnitDied(t, someUnitVar)` | needs `unitref`: `TriggerAddEventUnitDied(t, UnitRefFromUnit(someUnitVar))` |
| Re-registering `TriggerAddEventUnitDied` per spawn (one global "current unit"): each call appends a NEW dead-ref to the trigger -- they never get released, and the handler iterates all of them on every death. Manifested as steady FPS decay across a long session. Fix: register ONCE in InitTriggers with `UnitRefFromVariable("globalName")`; the trigger then tracks whatever the global currently holds. |
| `StringContains(...)` | not in real libs. Don't use. |
| Pre-game wall "TimerStart" on `libGame_gv_gameTimer` to skip the 30s pregame | timer call doesn't crash but has no effect. Real fix: kill the `StormGameStartPathingBlocker` / `StormGameStartPathingBlockerDiagonal` units. |

### Validator (`scripts/galaxy_validate.py`)

Parses every signature from `natives.galaxy`, the real HotS trigger libs, the patched base mapscript, and the base map's own `base.stormdata/*.galaxy`. Then it walks every function call in your overlay and checks:

- Function exists somewhere in the signature DB.
- Argument count matches.
- Argument types are compatible (handles `int → fixed` coercion, `null → reference`).
- Undefined `c_*` constants flagged (catches typos like `c_allianceIdEnemy`).

Runs as step 4 of `build-map.sh`, so the build fails before packing. **Does not catch** the dead-code crash (it does no reachability analysis on trigger registrations), C-style array declarations, non-ASCII bytes (`build-map.sh` checks those separately), or types it can't infer (struct field access, complex expressions). When the validator passes but the map crashes, suspect those.

---

## Build pipeline (`scripts/build-map.sh`)

1. Extract the base MPQ into `build/<MAP_NAME>/`.
2. **Lowercase top-level names** (the MPQ casing trap, below).
3. Patch `mapscript.galaxy` (`scripts/patch_mapscript.py`): inject include + InitLib, then run the map's `patch(ms)` hook. Line endings are preserved: Try Mode is CRLF, BHB is LF.
4. Non-ASCII guard, then `galaxy_validate.py`. Fail fast.
5. Copy `overlay/` over the tree, then repack to `build/<MAP_NAME>.stormmap`. Verify the listing.
6. **Symlink** (or copy, per `DEPLOY_MODE`) into `$HOTS_INSTALL/maps/heroes/singleplayermaps/<DEPLOY_SLOT>`. The game reads loose files in that folder in place of the built-in map. The script refuses to overwrite a real file there (e.g. an installed TryMode 2.0).

### MPQ casing trap

`mpqcli` preserves filename case from the source directory. The HotS engine looks up top-level files by exact lowercase name: `mapscript.galaxy`, `attributes`, `documentheader`, `mapinfo`, `triggers`, `banklist.xml`, `componentlist.stormcomponents`. CamelCase = silent init failure ("map fails immediately at load"). **BHB extracts CamelCase** (`MapScript.galaxy`, `Base.StormData/`); **Try Mode extracts lowercase**. `build-map.sh` lowercases every top-level entry and asserts the critical ones in the final listing.

---

## Launching HotS

Launch the game normally and pick **Try Mode** from the menu (Collection → any hero → Try, or the Try Mode entry). The game picks up the symlinked map. Direct-launching with a `.stormmap` argument does **not** work: it still hits login. Replacing the Try Mode slot is the reliable path.

Platform notes:
- **macOS native client:** `HOTS_INSTALL="/Applications/Heroes of the Storm"`. Symlink deploy works.
- **Windows:** run the scripts from Git Bash. Symlinks need Developer Mode; otherwise set `DEPLOY_MODE=copy` in `local.env`.
- **CrossOver / Wine:** point `HOTS_INSTALL` into the bottle's `drive_c/Program Files (x86)/Heroes of the Storm`. Build mpqcli natively. Symlinks inside the bottle resolve fine. For a clean cold start of a wedged client: `pkill -9 -f HeroesOfTheStorm; pkill -9 -f HeroesSwitcher; pkill -9 -f winewrapper`. Then launch `Support64/HeroesSwitcher_x64.exe -Displaymode 0` (windowed) via `cxstart --bottle "<bottle>"`. The Wine log (`--cx-log`) shows only SEH exceptions (e.g. `c0000420`), never Galaxy errors.

### What the logs show -- and don't

`GameLogs/*.Graphics.txt` covers rendering only. `GameLogs/*Crash/` only appears for HARD crashes (memory faults). The "all UI shown, no 3D world" symptom leaves nothing anywhere.

**There is no Galaxy error log.** The only reliable debug signal is "does the map load", so all Galaxy debugging is bisection. Chat output via `UIDisplayMessage(PlayerGroupAll(), c_messageAreaChat, StringToText(...))` is the printf once the map loads.

---

## Diagnosing failures

### "All UI shown, no 3D game world" (the most common symptom)

The script failed to compile or asserted during init. Causes, most common first:

1. **Dead-code assignment crash.** Function has `lv_x = whatever;` but isn't reachable from any registered handler call graph. Fix: call the function once from a known-reachable place. (See "Galaxy gotchas" above.)
2. Calls to non-existent natives or constants (catch with validator).
3. Wrong arg types (`unit` where `unitref` expected — catch with validator).
4. Global initialized with a non-literal expression.
5. Local declaration after a statement in the same function.
6. Non-ASCII byte somewhere in source, including `//` comments (`build-map.sh` blocks these).
7. C-style array declaration (`Type name[N];` instead of `Type[N] name;`).

### "Map fails immediately at load (returns to menu)"

Almost always the MPQ casing trap — top-level files in CamelCase.

### "Try Mode launches with vanilla content" (your overlay was ignored)

MPQ format and casing are fine; the problem is build/deploy. Check:

- `readlink "$HOTS_INSTALL/maps/heroes/singleplayermaps/(10)trymemode.stormmap"` points at your `build/<MAP_NAME>.stormmap`.
- The build output's mtime is recent.
- `grep -n '<LIB_PREFIX>_InitLib' build/<MAP_NAME>/mapscript.galaxy` shows your InitLib call.

### Bisection workflow when validator passes but map still crashes

This means it's the dead-code rule, a struct-field-typed arg the validator skipped, or a lib function whose signature we don't have. Process that actually works:

1. Revert ALL changes to the last known-loading version.
2. Add things back **one micro-step at a time**: a single declaration, a single statement, a single line. Build + launch + user-test between each.
3. When a step breaks the load, you've found the culprit in O(log N) iterations even though each iteration is slow.

Big-batch changes are a trap — when N things change at once and the validator passes, you spend more time bisecting than you would adding one line at a time.

---

## MPQ / stormmap structure

A `.stormmap` is an MPQ archive containing:

```
mapscript.galaxy            (entry point - InitMap() calls InitLibs())
attributes / attributes.version
mapinfo / mapinfo.version
documentheader
documentinfo / documentinfo.version
componentlist.stormcomponents
banklist.xml
preload.xml
regions / regions.version
objects / objects.version
triggers / triggers.version (compiled trigger binary - references mapscript funcs)
t3* (terrain binary files)
cellattribute_* (binary)
customminimap.dds / customminimap_hover.dds / minimap.tga
gamedata.version / gametext.version

base.stormassets/Assets/...        (custom textures)
base.stormdata/
    GameData.xml                   (root catalog - includes Mods/GameData/* XML)
    Includes.xml                   (mod dependencies)
    GameData/
        UnitData.xml, ActorData.xml, BehaviorData.xml, ...
    Modules/
        *.galaxy modules

<locale>.stormdata/localizeddata/
    gamestrings.txt
```

### File loading order at init

1. Engine reads `componentlist.stormcomponents` for component types.
2. `mapscript.galaxy` is parsed; `InitMap()` runs.
3. `InitMap()` calls `InitLibs()` → each `libXXX_InitLib()`.
4. Each `InitLib` runs `InitVariables()` then `InitTriggers()` (registers events).
5. Engine fires `MapInit` trigger; our handlers run.

---

## Base maps

**Default: Try Me Mode.** Every scaffolded map builds on it unless `--base`/`BASE_MAP` says otherwise. Any map in S2MA works as a base (`scripts/fetch-base-map.sh --list`). Whatever the base, the result is deployed into the **Try Mode slot** and launched from the Try Mode menu as a single-player game.

The template's `patch_mapscript.py` checks `ms.is_try_mode` and applies the matching recipe from `scripts/recipes.py`. Changing `BASE_MAP` needs no other edits.

| Recipe | Bases | What it does |
|---|---|---|
| `recipes.try_mode(ms, no_ai_heroes, minions_off, merc_camps_off, clear_dummies)` | Try Me Mode | Each flag removes one Try Mode system. All default off (vanilla Try Mode + your lib). |
| `recipes.battleground_quiet(ms, towns, merc_camps, watch_towers, tower_ai, minion_ai, talents, xp, map_mechanic, brawl_mode=True)` | Every standard battleground | Turns the gameplay loop off. Pass `True` to keep a system. |

Both reproduce, line for line, mapscript patches that loaded in-game (Try Mode with all four flags on; `battleground_quiet()` defaults on Blackheart's Bay). All 17 battlegrounds plus Try Me Mode build and validate with the template. Only those two configurations have been confirmed in-game, so treat other bases as "should work" until someone loads them.

### Try Me Mode

- One human player (player 1) with their hero already spawned, target dummies, an AI ally (Anduin), an AI enemy (Arthas), minions and merc camps.
- Extracts lowercase; mapscript is CRLF (preserved by the build).
- The target dummies, healing dummy and loot banners are placed units removed by id (`UnitFromId(...)`); see `recipes.py`.

### Battlegrounds

- Every battleground's `InitializeMap` trigger assigns the same five `libCore_gv_sYS*` flags (Towns, JungleCreepCamps, JungleWatchTowers, TowerAI, MinionAI). `sYSTalentsOn`, `sYSXPOn` and `sYSIsBrawlGame` are libCore globals the mapscript doesn't assign; the recipe inserts them after `sYSMinionAI`.
- **Map mechanics:** 12 battlegrounds start theirs with one `libMapM_gf_MapMechanicAdd(...)` line, which the recipe comments out. **Alterac Pass, Garden of Terror, Hanamura Temple, Silver City and Volskaya Foundry** don't; their mechanic still runs. Find its trigger in `build/<MAP_NAME>/mapscript.galaxy` and the map's `Lib*.galaxy` if you need it gone.
- Battlegrounds extract **CamelCase** (`MapScript.galaxy`, `Base.StormData/`); the build lowercases them.
- **`libCore_gv_cOMPUTER_Hostile = 15`** in single-player battleground context (confirmed on Blackheart's Bay). This is the only confirmed-working enemy player slot for spawning dummies. Players 6/11 either don't exist or aren't reliably hostile.
- **`HeroLiLi`** (and other `Hero*` unit types) can be spawned as player-15 dummies.
- **`TargetHeroDummy`** exists only in Try Me Mode's own UnitData; battleground bases don't have it.
- **`StormGameStartPathingBlocker` and `StormGameStartPathingBlockerDiagonal`** are the invisible pregame walls. Owned by player 0. Plain `UnitRemove` is a no-op on them; TryMode removes them via a specific filtered `UnitGroup` query — we haven't found a working in-game removal yet, so we currently accept the 30s pregame.
- **Towers/forts/cores** are spawned at MapInit. Plain `UnitRemove` works to drop them. **Do NOT `UnitKill` the core** — it triggers core-destroyed = game-over instantly.

---

## Known open problems (help wanted)

- **Removing the 30 s pregame wall on battleground bases.** `TimerStart` on `libGame_gv_gameTimer` has no effect. `UnitRemove` on `StormGameStartPathingBlocker*` is a no-op, and `UnitKill` tricks have crashed the script. TryMode 2.0 does it in its `BattleBegin` handler with a filtered `UnitGroup` query (`MimicGameLib.galaxy`). Workaround: start your logic with `TriggerAddEventTimeElapsed` at 30 s.
- **Purpose-built dummy units** via `UnitData.xml` overrides, instead of spawning real heroes as dummies.
