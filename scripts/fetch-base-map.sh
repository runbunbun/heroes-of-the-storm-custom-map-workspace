#!/usr/bin/env bash
# Fetch one or more base maps/mods from jamiephan/HeroesOfTheStorm_S2MA,
# pinned to the commit recorded for the refs/HeroesOfTheStorm_S2MA submodule.
#
# S2MA holds every .stormmap/.stormmod in the game (~230 MB), so it is kept
# as a blobless, sparse checkout: only the files you ask for are downloaded.
#
# Usage:
#   scripts/fetch-base-map.sh "Try Me Mode"            # -> maps/Try Me Mode.stormmap
#   scripts/fetch-base-map.sh "Blackheart's Bay"
#   scripts/fetch-base-map.sh "mods/Overwatch Data (Mod).stormmod"   # any repo path
#   scripts/fetch-base-map.sh --list                   # list available maps
#
# Files land at refs/HeroesOfTheStorm_S2MA/<path>; build-map.sh reads them
# from there via BASE_MAP in map.conf.

set -euo pipefail

KIT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$KIT_ROOT"
S2MA=refs/HeroesOfTheStorm_S2MA
URL=$(git config -f .gitmodules submodule.$S2MA.url)
PINNED=$(git ls-files -s "$S2MA" | awk '{print $2}')

# Initialise once: depth-1, blobless, sparse (root files only).
if ! git -C "$S2MA" rev-parse --git-dir >/dev/null 2>&1 || [[ "$(git -C "$S2MA" rev-parse --show-toplevel)" != "$KIT_ROOT/$S2MA" ]]; then
    echo "      initialising $S2MA (sparse, blobless) at ${PINNED:0:7}..."
    git submodule init "$S2MA" >/dev/null
    rm -rf "$S2MA"
    git clone -q --depth 1 --filter=blob:none --no-checkout "$URL" "$S2MA"
    git -C "$S2MA" sparse-checkout set --no-cone '/*' '!/*/'
    if ! git -C "$S2MA" cat-file -e "$PINNED^{commit}" 2>/dev/null; then
        git -C "$S2MA" fetch -q --depth 1 --filter=blob:none origin "$PINNED"
    fi
    git -C "$S2MA" checkout -q "$PINNED"
    git submodule absorbgitdirs "$S2MA" >/dev/null 2>&1 || true
fi

# Cone-mode sparse checkouts only accept directories; we add single files.
if [[ "$(git -C "$S2MA" config --bool core.sparseCheckoutCone 2>/dev/null)" == true ]]; then
    git -C "$S2MA" sparse-checkout set --no-cone '/*' '!/*/'
fi

if [[ "${1:-}" == "--list" ]]; then
    git -C "$S2MA" ls-tree --name-only HEAD maps/ | sed 's|^maps/||; s|\.stormmap$||'
    exit 0
fi

[[ $# -gt 0 ]] || { echo "usage: $0 \"<Map Name>\" | <repo path> | --list" >&2; exit 2; }

for name in "$@"; do
    if [[ "$name" == */* ]]; then rel="$name"; else rel="maps/$name.stormmap"; fi
    if [[ -f "$S2MA/$rel" ]]; then
        echo "      have $rel"
        continue
    fi
    if ! git -C "$S2MA" cat-file -e "HEAD:$rel" 2>/dev/null; then
        echo "ERROR: '$rel' not in S2MA at ${PINNED:0:7}. Try: $0 --list" >&2
        exit 1
    fi
    git -C "$S2MA" sparse-checkout add "/$rel"
    echo "      fetched $S2MA/$rel"
done
