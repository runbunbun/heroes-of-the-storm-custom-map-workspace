#!/usr/bin/env python3
"""Patch an extracted base map's mapscript.galaxy for a custom map.

Always does:
  - `include "<LIB_INCLUDE>"` after the last top-level include line
  - `<LIB_PREFIX>_InitLib();` after the last *_InitLib() call in InitLibs()

Then, if the map directory has a patch_mapscript.py defining
`patch(ms)`, calls it with a MapScript helper so the map can flip
libCore_gv_sYS* flags, disable triggers, remove units, etc.

Line endings are preserved (Try Mode's mapscript is CRLF, BHB's is LF),
so a diff against the vanilla file shows only your patches.

Usage: patch_mapscript.py <mapscript.galaxy> <map-dir> <LIB_INCLUDE> <LIB_PREFIX> [BASE_MAP]

scripts/recipes.py (importable from the hook) has ready-made Try Mode and
battleground patches.
"""

import importlib.util
import pathlib
import re
import sys


class MapScript:
    """Text wrapper handed to a map's patch(ms). Every edit asserts its
    marker matches exactly once, so a game patch that changes the base
    mapscript fails the build loudly instead of silently doing nothing."""

    def __init__(self, text, base_map=""):
        self.text = text
        self.base_map = base_map

    @property
    def is_try_mode(self):
        """True when the base is Try Me Mode (detected from its content, so
        it also works for a BASE_MAP given as a path)."""
        return "gv_pLAYER_AI_AllyHero" in self.text and "gt_TargetDummyInitialize" in self.text

    def count(self, s):
        return self.text.count(s)

    def sub(self, old, new):
        """Replace `old` (must occur exactly once) with `new`."""
        n = self.text.count(old)
        assert n == 1, f"marker found {n} times (need exactly 1): {old!r}"
        self.text = self.text.replace(old, new, 1)

    def set_global(self, name, value):
        """Change `    <name> = <anything>;` (an InitVariables-style
        assignment, must occur once) to `    <name> = <value>;`.
        e.g. ms.set_global("libCore_gv_sYSMinionAI", "false")"""
        pat = re.compile(r"^(\s*)" + re.escape(name) + r" = [^;\n]*;$", re.M)
        hits = pat.findall(self.text)
        assert len(hits) == 1, f"assignment to {name} found {len(hits)} times (need 1)"
        self.text = pat.sub(lambda m: f"{m.group(1)}{name} = {value};", self.text, count=1)

    def disable_line(self, line, tag="kit"):
        """Comment out a full statement line, e.g.
        ms.disable_line("TriggerExecute(gt_TargetDummyInitialize, true, true);")"""
        pat = re.compile(r"^(\s*)" + re.escape(line.strip()) + r"$", re.M)
        hits = pat.findall(self.text)
        assert len(hits) == 1, f"line found {len(hits)} times (need 1): {line!r}"
        self.text = pat.sub(lambda m: f"{m.group(1)}// [{tag}] disabled: {line.strip()}", self.text, count=1)

    def insert_after(self, marker, new_text):
        """Insert new_text immediately after `marker` (must occur once)."""
        self.sub(marker, marker + new_text)


def inject_lib(ms, lib_include, lib_prefix):
    includes = list(re.finditer(r'^include "[^"]+"[ \t]*;?[ \t]*$', ms.text, re.M))
    assert includes, "no top-level include lines found in mapscript"
    last = includes[-1]
    ms.text = ms.text[: last.end()] + f'\ninclude "{lib_include}"' + ms.text[last.end():]

    m = re.search(r"^void InitLibs \(\) \{\n(.*?)^\}", ms.text, re.M | re.S)
    assert m, "void InitLibs () { ... } not found in mapscript"
    body = m.group(1)
    calls = list(re.finditer(r"^(\s*)lib\w+_InitLib\(\);[ \t]*$", body, re.M))
    assert calls, "no lib*_InitLib(); calls inside InitLibs()"
    c = calls[-1]
    pos = m.start(1) + c.end()
    ms.text = ms.text[:pos] + f"\n{c.group(1)}{lib_prefix}_InitLib();" + ms.text[pos:]


def main():
    path, map_dir, lib_include, lib_prefix = sys.argv[1:5]
    base_map = sys.argv[5] if len(sys.argv) > 5 else ""
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # for `import recipes`
    path = pathlib.Path(path)
    raw = path.read_bytes().decode("ascii")
    crlf = "\r\n" in raw
    ms = MapScript(raw.replace("\r\n", "\n"), base_map)

    inject_lib(ms, lib_include, lib_prefix)

    hook = pathlib.Path(map_dir) / "patch_mapscript.py"
    if hook.is_file():
        spec = importlib.util.spec_from_file_location("map_patch", hook)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        if not hasattr(mod, "patch"):
            sys.exit(f"ERROR: {hook} must define patch(ms)")
        mod.patch(ms)
        print(f"      applied {hook.name}")

    out = ms.text.replace("\n", "\r\n") if crlf else ms.text
    try:
        data = out.encode("ascii")
    except UnicodeEncodeError as e:
        sys.exit(f"ERROR: non-ASCII text introduced into mapscript: {e}")
    path.write_bytes(data)


if __name__ == "__main__":
    try:
        main()
    except AssertionError as e:
        sys.exit(f"ERROR: mapscript patch failed: {e}")
