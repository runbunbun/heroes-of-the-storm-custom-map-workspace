# Notice

## Not affiliated with Blizzard

This is an unofficial, fan-made project. It is not affiliated with, endorsed by, sponsored by, or approved by Blizzard Entertainment, Inc.

Heroes of the Storm, StarCraft, Battle.net, Blizzard Entertainment, and related names and logos are trademarks or registered trademarks of Blizzard Entertainment, Inc. The Galaxy scripting language, its runtime, its native functions, the game's trigger libraries, and all game data, maps, art, audio and text are the property of Blizzard Entertainment, Inc. They are referred to here only to describe what this kit works with.

## What the license covers

The MIT license in [`LICENSE`](LICENSE) covers **only the original work in this repository**:

- the scripts in `scripts/` (build pipeline, validator, recipes, setup)
- the template in `templates/`
- the documentation (`README.md`, `CLAUDE.md`, `docs/`)
- `patches/hash-library-macos-endian.patch` (a small portability change to hash-library, which stays under its own zlib license)

It does **not** cover, and grants no rights to:

- any Blizzard Entertainment intellectual property, including the content listed above
- the short excerpts of Blizzard's map scripts that `scripts/recipes.py` and the docs quote so a patch can find where to apply. Those lines remain Blizzard's.
- any submodule listed below

## No game files in this repository

This repository contains **no Blizzard game files**: no maps, mods, game data, trigger libraries or `natives.galaxy`. The setup scripts and git submodules fetch them on your machine from the third-party repositories below. Nothing fetched is committed here.

## Submodules (separate projects, their own terms)

| Path | Project | License |
|---|---|---|
| `refs/HeroesOfTheStorm_TryMode2.0` | [jamiephan/HeroesOfTheStorm_TryMode2.0](https://github.com/jamiephan/HeroesOfTheStorm_TryMode2.0) | MIT (its own code) |
| `refs/HeroesOfTheStorm_Gamedata` | [jamiephan/HeroesOfTheStorm_Gamedata](https://github.com/jamiephan/HeroesOfTheStorm_Gamedata) | **None.** Extracted Blizzard game data. |
| `refs/HeroesOfTheStorm_S2MA` | [jamiephan/HeroesOfTheStorm_S2MA](https://github.com/jamiephan/HeroesOfTheStorm_S2MA) | **None.** Unmodified Blizzard map and mod files. |
| `refs/sc2-dev` | [grum/sc2-dev](https://github.com/grum/sc2-dev) | **None.** Extracted StarCraft II engine files, including `natives.galaxy`. |
| `vendor/mpqcli-src` | [thegraydot/mpqcli](https://github.com/thegraydot/mpqcli) | MIT |
| `vendor/mpqcli-src/extern/StormLib` | [ladislav-zezula/StormLib](https://github.com/ladislav-zezula/StormLib) | MIT |
| `vendor/mpqcli-src/extern/hash-library` | [stbrumme/hash-library](https://github.com/stbrumme/hash-library) | zlib |
| `vendor/mpqcli-src/extern/CLI11` | [CLIUtils/CLI11](https://github.com/CLIUtils/CLI11) | BSD 3-Clause |
| `vendor/mpqcli-src/extern/Catch2` | [catchorg/Catch2](https://github.com/catchorg/Catch2) | Boost Software License 1.0 |
| `vendor/mpqcli-src/extern/subprocess.h` | [sheredom/subprocess.h](https://github.com/sheredom/subprocess.h) | Public domain (Unlicense) |

The three repositories marked **None** hold content that belongs to Blizzard Entertainment. This project's MIT license does not apply to them, and this project grants no rights to their contents.

## Maps you build

A map built with this kit is a stock Blizzard map with your script layered on top, so **it contains Blizzard data**. Its use and distribution are governed by Blizzard's End User License Agreement and any applicable Blizzard terms for custom content, **not** by this project's license. The MIT license lets you use this kit's own code for any purpose, including commercially. It gives you no rights to Blizzard's content. Before you share or monetize a map, check that Blizzard's current terms allow it. You are responsible for how you use and distribute what you build.

This notice is not legal advice.
