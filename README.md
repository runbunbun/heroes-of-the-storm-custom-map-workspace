# Heroes of the Storm custom map kit

Build your own **single-player custom maps for Heroes of the Storm**, e.g. training drills, challenge modes and sandboxes. Write Galaxy script against a stock map, and the kit packs it and swaps it into the game's Try Mode slot. The kit is set up to be driven by [Claude Code](https://claude.com/claude-code) (or another coding agent): `CLAUDE.md` holds everything we learned the hard way about Galaxy, and the reference repos are submodules the agent can grep instead of guessing.

Galaxy has no offline compiler, no error log and no line numbers. A map either loads or it doesn't. The kit makes that loop bearable:

- **Validator**: checks every native/lib call's name, arg count and arg types against the real signatures before you launch.
- **Symlink deploy**: the game reads your build output directly. Rebuild, re-enter Try Mode, and the new version is live. No restart.
- **Guards** for the silent killers: the MPQ filename-casing trap, and non-ASCII bytes (even in comments).
- **Reference submodules**: engine natives, the real HotS trigger libs, all game data XML, every stock map, and TryMode 2.0's working Galaxy.

## Requirements

- Heroes of the Storm, installed and launchable (macOS native, Windows, or Wine/CrossOver).
- `git`, `python3`, `cmake` and a C++17 compiler (to build `mpqcli`). On Windows, use Git Bash.
- ~1 GB disk for the reference repos.

## Setup

```bash
git clone https://github.com/runbunbun/heroes-of-the-storm-custom-map-workspace
cd heroes-of-the-storm-custom-map-workspace
scripts/setup.sh
```

`setup.sh` initializes the submodules (shallow) and builds `mpqcli`. It also sparse-fetches the Try Me Mode base map and writes `local.env` with your auto-detected HotS install path. Check `local.env` if detection failed.

## Your first map

```bash
scripts/new-map.sh my-first-map          # scaffold maps/my-first-map from templates/hello-world
scripts/build-map.sh maps/my-first-map   # validate, pack, deploy as Try Mode
```

Launch HotS and start **Try Mode**. You should see `[MyFirstMap] loaded.` in chat. Type `hello` in chat to try the sample command. Edit `maps/my-first-map/overlay/base.stormdata/*.galaxy`, rebuild, then leave and re-enter Try Mode.

To restore vanilla Try Mode: `scripts/undeploy.sh`.

With Claude Code, open the repo and describe the map you want. It reads `CLAUDE.md` automatically.

## Layout

| Path | What |
|---|---|
| `CLAUDE.md` | Galaxy language reference, gotchas, pipeline, diagnosis. Read by Claude Code; `AGENTS.md` links to it. |
| `scripts/` | `setup.sh`, `new-map.sh`, `build-map.sh`, `galaxy_validate.py`, `patch_mapscript.py`, `recipes.py`, `fetch-base-map.sh`, `undeploy.sh` |
| `templates/hello-world/` | Minimal map: `map.conf`, `overlay/`, and a `patch_mapscript.py` that applies the right recipe for its base map |
| `maps/` | Your maps. Gitignored; they're yours, not the kit's. |
| `refs/` | Submodules: [HeroesOfTheStorm_Gamedata](https://github.com/jamiephan/HeroesOfTheStorm_Gamedata), [HeroesOfTheStorm_S2MA](https://github.com/jamiephan/HeroesOfTheStorm_S2MA) (sparse), [HeroesOfTheStorm_TryMode2.0](https://github.com/jamiephan/HeroesOfTheStorm_TryMode2.0), [sc2-dev](https://github.com/grum/sc2-dev) |
| `vendor/mpqcli-src/` | Submodule: [thegraydot/mpqcli](https://github.com/thegraydot/mpqcli), built into `vendor/mpqcli/` |
| `patches/` | Local fixes applied by `setup.sh` (macOS `endian.h` for hash-library) |
| `docs/REFERENCES.md` | What each reference is for, plus online docs |

## Base maps

New maps build on **Try Me Mode** by default. Any stock map works as a base: all 17 battlegrounds, arenas, brawls and sandboxes.

```bash
scripts/fetch-base-map.sh --list
scripts/new-map.sh my-map --base "Cursed Hollow"
```

Whatever the base, the map is deployed into the Try Mode slot and played from the Try Mode menu. The template detects the base and applies the matching recipe from `scripts/recipes.py`. On Try Mode, each recipe flag strips one system: AI heroes, minions, merc camps, dummies. On a battleground, it turns off towers, minions, merc camps, talents, XP and the map mechanic, and each can be kept with a flag. See "Base maps" in `CLAUDE.md`.

## Credits

The heavy lifting is in the referenced projects: [jamiephan](https://github.com/jamiephan)'s extracted game data, map archive and TryMode 2.0; [grum/sc2-dev](https://github.com/grum/sc2-dev)'s natives; [thegraydot/mpqcli](https://github.com/thegraydot/mpqcli) and [StormLib](https://github.com/ladislav-zezula/StormLib).

## Legal

This is an unofficial fan project, **not affiliated with or endorsed by Blizzard Entertainment**. Heroes of the Storm, Galaxy, and all game data, maps and trigger libraries are Blizzard's property.

- The kit's own code and docs are [MIT licensed](LICENSE). The license covers only that original work.
- **This repo contains no Blizzard game files.** Submodules and setup scripts fetch them from third-party projects, which keep their own terms. Three of them hold Blizzard material and have no license.
- **Maps you build contain Blizzard data** and are governed by Blizzard's EULA and custom-content terms, not by this license. Check those before sharing or monetizing a map.

Full details, including every submodule's license: [NOTICE.md](NOTICE.md).
