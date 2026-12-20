#!/usr/bin/env bash
# One-time setup after cloning:
#   1. init reference submodules (shallow)
#   2. build mpqcli from source -> vendor/mpqcli/mpqcli
#   3. sparse-init the S2MA submodule and fetch the default base map
#   4. write local.env (your HotS install path) if it doesn't exist
#
# Safe to re-run: every step skips work that's already done.
#
# Usage: scripts/setup.sh [--skip-gamedata]
#   --skip-gamedata  don't fetch refs/HeroesOfTheStorm_Gamedata (~400 MB).
#                    The validator then can't check lib (libGame_*, libCore_*)
#                    calls, and Claude can't grep hero/ability data.

set -euo pipefail

KIT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$KIT_ROOT"

SKIP_GAMEDATA=0
for arg in "$@"; do
    case "$arg" in
        --skip-gamedata) SKIP_GAMEDATA=1 ;;
        *) echo "unknown option: $arg" >&2; exit 2 ;;
    esac
done

need() { command -v "$1" >/dev/null 2>&1 || { echo "ERROR: '$1' is required ($2)" >&2; exit 1; }; }
need git "https://git-scm.com"
need python3 "used by the build + validator"
need cmake "brew install cmake / apt install cmake -- needed to build mpqcli"

# --- 1. Reference submodules ------------------------------------------------

echo "[1/4] Initialising reference submodules (shallow)..."
SUBS=(refs/HeroesOfTheStorm_TryMode2.0 refs/sc2-dev vendor/mpqcli-src)
[[ $SKIP_GAMEDATA == 1 ]] || SUBS+=(refs/HeroesOfTheStorm_Gamedata)
git submodule update --init --depth 1 "${SUBS[@]}"
git -C vendor/mpqcli-src submodule update --init --depth 1

# --- 2. Build mpqcli ---------------------------------------------------------

echo "[2/4] Building mpqcli..."
MPQCLI_OUT="$KIT_ROOT/vendor/mpqcli/mpqcli"
case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*) MPQCLI_OUT="$MPQCLI_OUT.exe" ;;
esac
if [[ -x "$MPQCLI_OUT" ]]; then
    echo "      already built: $MPQCLI_OUT"
else
    # hash-library includes <endian.h>, which macOS doesn't have.
    if [[ "$(uname -s)" == Darwin ]]; then
        HL=vendor/mpqcli-src/extern/hash-library
        if git -C "$HL" apply --check "$KIT_ROOT/patches/hash-library-macos-endian.patch" 2>/dev/null; then
            git -C "$HL" apply "$KIT_ROOT/patches/hash-library-macos-endian.patch"
            echo "      applied macOS endian.h patch to hash-library"
        fi
    fi
    cmake -S vendor/mpqcli-src -B vendor/mpqcli-src/build/release \
        -DCMAKE_BUILD_TYPE=Release -DMPQCLI_BUILD_TESTING=OFF > build-mpqcli.log 2>&1 \
        || { echo "ERROR: cmake configure failed, see build-mpqcli.log" >&2; exit 1; }
    cmake --build vendor/mpqcli-src/build/release --config Release -j >> build-mpqcli.log 2>&1 \
        || { echo "ERROR: mpqcli build failed, see build-mpqcli.log" >&2; exit 1; }
    mkdir -p vendor/mpqcli
    BIN=$(find vendor/mpqcli-src/build/release -type f \( -name mpqcli -o -name mpqcli.exe \) -perm -u+x | head -1)
    [[ -n "$BIN" ]] || { echo "ERROR: built mpqcli binary not found" >&2; exit 1; }
    cp "$BIN" "$MPQCLI_OUT"
    rm -f build-mpqcli.log
    echo "      built $MPQCLI_OUT"
fi

# --- 3. S2MA (sparse) + default base map -------------------------------------

echo "[3/4] Fetching base map(s) from S2MA (sparse checkout)..."
"$KIT_ROOT/scripts/fetch-base-map.sh" "Try Me Mode"

# --- 4. local.env -------------------------------------------------------------

echo "[4/4] Checking local.env..."
if [[ -f local.env ]]; then
    echo "      local.env exists, leaving it alone"
else
    detected=""
    for c in \
        "/Applications/Heroes of the Storm" \
        "/c/Program Files (x86)/Heroes of the Storm" \
        "/c/Program Files/Heroes of the Storm" \
        "$HOME/CXPBottles/"*"/drive_c/Program Files (x86)/Heroes of the Storm" \
        "$HOME/Library/Application Support/CrossOver/Bottles/"*"/drive_c/Program Files (x86)/Heroes of the Storm"
    do
        [[ -d "$c" ]] && { detected="$c"; break; }
    done
    sed "s|^HOTS_INSTALL=.*|HOTS_INSTALL=\"${detected}\"|" local.env.example > local.env
    if [[ -n "$detected" ]]; then
        echo "      wrote local.env (HOTS_INSTALL=$detected)"
    else
        echo "      wrote local.env -- HotS not auto-detected, set HOTS_INSTALL in it"
    fi
fi

echo ""
echo "Setup done. Next:"
echo "  scripts/new-map.sh my-first-map     # scaffold a map under maps/"
echo "  scripts/build-map.sh maps/my-first-map"
