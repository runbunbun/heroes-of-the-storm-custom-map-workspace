#!/usr/bin/env bash
# Scaffold a new map from templates/hello-world.
#
# Usage: scripts/new-map.sh <kebab-name> [--prefix libXX] [--base "Map Name"]
#   scripts/new-map.sh dodge-trainer                 -> maps/dodge-trainer/, DodgeTrainer.galaxy, libDT_*
#   scripts/new-map.sh aim-lab --prefix libAimLab --base "Blackheart's Bay"

set -euo pipefail
KIT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
die() { echo "ERROR: $*" >&2; exit 1; }

[[ $# -ge 1 ]] || die "usage: $0 <kebab-name> [--prefix libXX] [--base \"Map Name\"]"
NAME="$1"; shift
[[ "$NAME" =~ ^[a-z][a-z0-9-]*$ ]] || die "name must be kebab-case (a-z, 0-9, -)"
PREFIX=""; BASE=""
while [[ $# -gt 0 ]]; do
    case "$1" in
        --prefix) PREFIX="$2"; shift 2 ;;
        --base) BASE="$2"; shift 2 ;;
        *) die "unknown option $1" ;;
    esac
done

CAMEL=$(awk -F- '{for(i=1;i<=NF;i++) printf "%s", toupper(substr($i,1,1)) substr($i,2)}' <<<"$NAME")
[[ -n "$PREFIX" ]] || PREFIX="lib$(awk -F- '{for(i=1;i<=NF;i++) printf "%s", toupper(substr($i,1,1))}' <<<"$NAME")"
[[ "$PREFIX" =~ ^lib[A-Za-z0-9]+$ ]] || die "prefix must look like libXX"
case "$PREFIX" in libCore|libGame|libNtve|libMapM|libAIAI|libUIUI|libSprt|libSond|libGDHL|libStEx|libHW)
    die "prefix $PREFIX collides with a Blizzard/template lib, pass --prefix" ;; esac

DEST="$KIT_ROOT/maps/$NAME"
[[ ! -e "$DEST" ]] || die "$DEST already exists"
cp -R "$KIT_ROOT/templates/hello-world" "$DEST"

OD="$DEST/overlay/base.stormdata"
mv "$OD/HelloWorld.galaxy" "$OD/$CAMEL.galaxy"
mv "$OD/HelloWorld_h.galaxy" "$OD/${CAMEL}_h.galaxy"
for f in "$OD/$CAMEL.galaxy" "$OD/${CAMEL}_h.galaxy" "$DEST/map.conf"; do
    sed -i.bak -e "s/HelloWorld/$CAMEL/g" -e "s/libHW/$PREFIX/g" -e "s/\[Hello World\]/[$CAMEL]/g" "$f"
    rm -f "$f.bak"
done
if [[ -n "$BASE" ]]; then
    sed -i.bak "s|^BASE_MAP=.*|BASE_MAP=\"$BASE\"|" "$DEST/map.conf" && rm -f "$DEST/map.conf.bak"
    "$KIT_ROOT/scripts/fetch-base-map.sh" "$BASE"
fi

echo "Created maps/$NAME  (entry: $CAMEL.galaxy, prefix: ${PREFIX}_)"
echo "Build + deploy:  scripts/build-map.sh maps/$NAME"
