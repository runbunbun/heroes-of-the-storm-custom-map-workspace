#!/usr/bin/env bash
# Build a custom map and deploy it into the Try Mode slot.
#
# Usage: scripts/build-map.sh maps/<name> [--no-deploy]
#
# Pipeline:
#   1. extract the base map (map.conf BASE_MAP) into build/<name>/
#   2. lowercase top-level names (the MPQ casing trap -- see CLAUDE.md)
#   3. patch mapscript.galaxy: include + InitLib your lib, then the map's
#      own patch_mapscript.py hook
#   4. non-ASCII guard + Galaxy signature/type validation
#   5. overlay maps/<name>/overlay/ onto the extracted tree, repack the MPQ
#   6. deploy: symlink (or copy) build/<MAP_NAME>.stormmap into
#      <HOTS_INSTALL>/maps/heroes/singleplayermaps/<DEPLOY_SLOT>
#
# After the first deploy, rebuilding is enough: re-enter Try Mode in the
# running client and it loads the new file. No client restart needed.

set -euo pipefail

KIT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

die() { echo "ERROR: $*" >&2; exit 1; }

[[ $# -ge 1 ]] || die "usage: $0 maps/<name> [--no-deploy]"
MAP_DIR="$(cd "$1" && pwd)" || die "no such map dir: $1"
DEPLOY=1
[[ "${2:-}" == "--no-deploy" ]] && DEPLOY=0

# --- Config -----------------------------------------------------------------

[[ -f "$MAP_DIR/map.conf" ]] || die "$MAP_DIR/map.conf missing (see templates/hello-world)"
DEPLOY_SLOT="(10)trymemode.stormmap"
DEPLOY_MODE=symlink
HOTS_INSTALL=""
# shellcheck disable=SC1091
[[ -f "$KIT_ROOT/local.env" ]] && source "$KIT_ROOT/local.env"
# shellcheck disable=SC1091
source "$MAP_DIR/map.conf"
: "${MAP_NAME:?map.conf must set MAP_NAME}"
: "${BASE_MAP:?map.conf must set BASE_MAP}"
: "${LIB_INCLUDE:?map.conf must set LIB_INCLUDE}"
: "${LIB_PREFIX:?map.conf must set LIB_PREFIX}"

if [[ "$BASE_MAP" == /* ]]; then
    BASE_MPQ="$BASE_MAP"
else
    BASE_MPQ="$KIT_ROOT/refs/HeroesOfTheStorm_S2MA/maps/$BASE_MAP.stormmap"
fi
OVERLAY_DIR="$MAP_DIR/overlay"
BUILD_ROOT="$KIT_ROOT/build"
BUILD_DIR="$BUILD_ROOT/$MAP_NAME"
OUTPUT_MPQ="$BUILD_ROOT/$MAP_NAME.stormmap"
LOG_PREFIX="$BUILD_ROOT/$MAP_NAME"

MPQCLI="$KIT_ROOT/vendor/mpqcli/mpqcli"
[[ -x "$MPQCLI" ]] || MPQCLI="$MPQCLI.exe"
[[ -x "$MPQCLI" ]] || die "mpqcli not built -- run scripts/setup.sh"
[[ -f "$BASE_MPQ" ]] || die "base map missing: $BASE_MPQ -- run: scripts/fetch-base-map.sh \"$BASE_MAP\""
[[ -f "$OVERLAY_DIR/base.stormdata/$LIB_INCLUDE.galaxy" ]] \
    || die "expected entry file $OVERLAY_DIR/base.stormdata/$LIB_INCLUDE.galaxy"

mkdir -p "$BUILD_ROOT"

# --- 1. Extract ---------------------------------------------------------------

echo "[1/6] Extracting $(basename "$BASE_MPQ")..."
rm -rf "$BUILD_DIR"
mkdir -p "$BUILD_DIR"
"$MPQCLI" extract -o "$BUILD_DIR" "$BASE_MPQ" > "$LOG_PREFIX-extract.log" 2>&1 \
    || die "extract failed, see $LOG_PREFIX-extract.log"
rm -f "$BUILD_DIR/(listfile)" "$BUILD_DIR/(attributes)"

# --- 2. Lowercase top level ----------------------------------------------------
# The engine looks up top-level files (mapscript.galaxy, attributes, mapinfo,
# documentheader, triggers, ...) by exact lowercase name. Some maps (e.g.
# Blackheart's Bay) extract CamelCase. *.StormData dirs -> *.stormdata.

echo "[2/6] Normalising top-level casing..."
for p in "$BUILD_DIR"/*; do
    b=$(basename "$p")
    lc=$(printf '%s' "$b" | tr '[:upper:]' '[:lower:]')
    if [[ "$b" != "$lc" ]]; then
        # two-step rename: case-insensitive filesystems treat Foo -> foo as a no-op
        mv "$p" "$BUILD_DIR/.rename-tmp" && mv "$BUILD_DIR/.rename-tmp" "$BUILD_DIR/$lc"
    fi
done
for f in mapscript.galaxy attributes documentheader mapinfo; do
    [[ -e "$BUILD_DIR/$f" ]] || die "expected $f at map root after extract"
done

# --- 3. Patch mapscript ----------------------------------------------------------

echo "[3/6] Patching mapscript.galaxy..."
MS="$BUILD_DIR/mapscript.galaxy"
python3 "$KIT_ROOT/scripts/patch_mapscript.py" "$MS" "$MAP_DIR" "$LIB_INCLUDE" "$LIB_PREFIX" "$BASE_MAP"

# --- 4. ASCII guard + validate ---------------------------------------------------

echo "[4/6] Checking overlay for non-ASCII bytes + validating Galaxy..."
if non_ascii=$(LC_ALL=C grep -rnE $'[\x80-\xff]' "$OVERLAY_DIR" --include='*.galaxy' 2>/dev/null); then
    echo "$non_ascii" >&2
    die "non-ASCII bytes in .galaxy files (crashes the map at load, even in comments)"
fi
REAL_LIBS="$KIT_ROOT/refs/HeroesOfTheStorm_Gamedata/mods/heroesdata.stormmod/base.stormdata/triggerlibs"
SIGS="$REAL_LIBS/*.galaxy:$MS:$BUILD_DIR/base.stormdata/**/*.galaxy"
GALAXY_OVERLAY_BASE="$OVERLAY_DIR/base.stormdata" GALAXY_EXTRA_SIGS="$SIGS" \
    python3 "$KIT_ROOT/scripts/galaxy_validate.py"

# --- 5. Overlay + repack -----------------------------------------------------------

echo "[5/6] Overlaying + repacking..."
cp -R "$OVERLAY_DIR/." "$BUILD_DIR/"
rm -f "$OUTPUT_MPQ"
"$MPQCLI" create --game starcraft2 "$OUTPUT_MPQ" "$BUILD_DIR" > "$LOG_PREFIX-repack.log" 2>&1 \
    || die "repack failed, see $LOG_PREFIX-repack.log"
[[ -f "$OUTPUT_MPQ" ]] || die "repack produced no output, see $LOG_PREFIX-repack.log"

listing=$("$MPQCLI" list "$OUTPUT_MPQ")
for name in mapscript.galaxy attributes documentheader mapinfo "base.stormdata\\$LIB_INCLUDE.galaxy"; do
    grep -qxF "$name" <<<"$listing" || die "'$name' missing from MPQ listing"
done

# --- 6. Deploy ---------------------------------------------------------------------

if [[ $DEPLOY == 0 ]]; then
    echo "[6/6] Skipping deploy (--no-deploy)"
    echo ""; echo "Built: $OUTPUT_MPQ"; exit 0
fi
echo "[6/6] Deploying..."
[[ -n "$HOTS_INSTALL" && -d "$HOTS_INSTALL" ]] \
    || die "HOTS_INSTALL not set or missing ('$HOTS_INSTALL') -- edit $KIT_ROOT/local.env"
DEPLOY_DIR="$HOTS_INSTALL/maps/heroes/singleplayermaps"
DEPLOY_TARGET="$DEPLOY_DIR/$DEPLOY_SLOT"
mkdir -p "$DEPLOY_DIR"

if [[ -e "$DEPLOY_TARGET" && ! -L "$DEPLOY_TARGET" && "$DEPLOY_MODE" == symlink ]]; then
    die "$DEPLOY_TARGET is a real file (another mod?) -- move it aside first"
fi
case "$DEPLOY_MODE" in
    symlink)
        if [[ "$(readlink "$DEPLOY_TARGET" 2>/dev/null || true)" != "$OUTPUT_MPQ" ]]; then
            rm -f "$DEPLOY_TARGET"
            ln -s "$OUTPUT_MPQ" "$DEPLOY_TARGET"
            echo "      symlinked $DEPLOY_TARGET -> $OUTPUT_MPQ"
        fi ;;
    copy)
        rm -f "$DEPLOY_TARGET"
        cp "$OUTPUT_MPQ" "$DEPLOY_TARGET"
        echo "      copied to $DEPLOY_TARGET" ;;
    *) die "DEPLOY_MODE must be symlink or copy" ;;
esac

echo ""
echo "Built: $OUTPUT_MPQ"
echo "Start Try Mode in HotS (or re-enter it) to load the map."
echo "Undo with: scripts/undeploy.sh"
