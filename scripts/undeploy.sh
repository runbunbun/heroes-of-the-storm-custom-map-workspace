#!/usr/bin/env bash
# Remove the kit's Try Mode override so the game uses vanilla Try Mode again.
# Only removes a symlink pointing into this kit's build/ (or a file you pass --force for).
set -euo pipefail
KIT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEPLOY_SLOT="(10)trymemode.stormmap"
# shellcheck disable=SC1091
source "$KIT_ROOT/local.env"
T="$HOTS_INSTALL/maps/heroes/singleplayermaps/$DEPLOY_SLOT"
if [[ -L "$T" ]]; then
    case "$(readlink "$T")" in
        "$KIT_ROOT/build/"*) rm "$T"; echo "removed $T" ;;
        *) echo "$T points outside this kit ($(readlink "$T")), leaving it" >&2; exit 1 ;;
    esac
elif [[ -e "$T" ]]; then
    [[ "${1:-}" == "--force" ]] || { echo "$T is a real file (copy deploy or another mod); rerun with --force to delete" >&2; exit 1; }
    rm "$T"; echo "removed $T"
else
    echo "nothing deployed at $T"
fi
