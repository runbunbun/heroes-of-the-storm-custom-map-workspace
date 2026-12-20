#!/usr/bin/env python3
"""
Galaxy script validator for kit maps (run by scripts/build-map.sh).

Catches the bugs we keep hitting at runtime:
  - calling a native that doesn't exist (e.g. c_allianceIdEnemy)
  - wrong argument count
  - wrong argument type (e.g. passing `unit` where `unitref` is expected)

Signature sources, in priority order:
  1. refs/sc2-dev/.../natives.galaxy -- engine natives
  2. GALAXY_EXTRA_SIGS -- build-map.sh passes the real HotS trigger libs
     (refs/HeroesOfTheStorm_Gamedata/.../triggerlibs), the patched base
     mapscript, and the base map's own base.stormdata/*.galaxy
  3. GALAXY_OVERLAY_BASE/**/*.galaxy -- your map's own functions + globals

Validation scope (kept narrow to stay practical):
  - Only validates calls to KNOWN functions. Unknown calls are skipped
    silently -- they may be in a stormmod we haven't extracted.
  - For each argument: infer type from literal / declared variable /
    function return type. Skip unrecognisable expressions.
  - Allow safe coercions: int -> fixed, null -> any reference type,
    same-named types.

Does NOT catch (see CLAUDE.md): the dead-code assignment crash, C-style
array declarations, types it can't infer (struct fields, complex exprs).

Usage (manual):
  GALAXY_OVERLAY_BASE=maps/<name>/overlay/base.stormdata \
      python3 scripts/galaxy_validate.py

Exit non-zero on any ERROR.
"""

import os
import re
import sys
import glob

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NATIVES = os.path.join(
    KIT_ROOT, "refs/sc2-dev/Mods/Core.SC2Mod/Base.SC2Data/TriggerLibs/natives.galaxy"
)
# Overlay to validate (required). GALAXY_EXTRA_SIGS is an os.pathsep-separated
# list of extra .galaxy files/globs to read signatures from.
RC_BASE = os.environ.get("GALAXY_OVERLAY_BASE")
if not RC_BASE:
    sys.exit("set GALAXY_OVERLAY_BASE to your map's overlay/base.stormdata dir")
if not os.path.isfile(NATIVES):
    sys.exit(f"missing {NATIVES} -- run scripts/setup.sh")
_EXTRA_SIGS = []
for _pat in filter(None, os.environ.get("GALAXY_EXTRA_SIGS", "").split(os.pathsep)):
    _EXTRA_SIGS += glob.glob(_pat, recursive=True)
SIG_SOURCES = [NATIVES] + _EXTRA_SIGS + glob.glob(f"{RC_BASE}/**/*.galaxy", recursive=True)

RC_FILES = sorted(glob.glob(f"{RC_BASE}/**/*.galaxy", recursive=True))


# ---------------------------------------------------------------------------
# Lexer-ish helpers
# ---------------------------------------------------------------------------

RE_BLOCK_COMMENT = re.compile(r"/\*[\s\S]*?\*/")
RE_LINE_COMMENT = re.compile(r"//.*$", re.MULTILINE)
RE_STRING = re.compile(r'"(?:[^"\\]|\\.)*"')


def strip_comments(code):
    code = RE_BLOCK_COMMENT.sub("", code)
    code = RE_LINE_COMMENT.sub("", code)
    return code


def mask_strings(code):
    """Replace string contents with empty strings so commas/parens inside
    don't confuse the call parser. Keeps the "" so type-inference still
    sees a string literal."""
    return RE_STRING.sub('""', code)


# ---------------------------------------------------------------------------
# Type model
# ---------------------------------------------------------------------------

# Galaxy primitive types we recognise. Aliased forms map to canonical.
TYPE_ALIASES = {
    "boolean": "bool",
    "real": "fixed",
}

# Pairs that are allowed to coerce without error.
COERCIONS = {
    ("int", "fixed"),       # int promotes to fixed
    ("null", "*"),          # null matches any reference type (handled in check)
}

REFERENCE_TYPES = {
    "unit", "unitref", "unitgroup", "unitfilter",
    "trigger", "timer", "region", "point", "playergroup",
    "abilcmd", "order", "actor", "actorscope", "string", "text",
    "soundlink", "camerainfo", "bitmask", "color", "wave",
    "transmissionsource", "effecthistory", "objective", "marker",
    "modelfaction", "control", "dialog", "dialogcontrol", "bank",
    "preset", "abilityref",
}


def normalise_type(t):
    t = t.strip()
    return TYPE_ALIASES.get(t, t)


def types_compatible(actual, expected):
    """Is `actual` acceptable where `expected` is wanted?"""
    if actual is None or expected is None:
        return True  # unknown – skip
    a = normalise_type(actual)
    e = normalise_type(expected)
    if a == e:
        return True
    if a == "null" and e in REFERENCE_TYPES:
        return True
    if (a, e) in COERCIONS:
        return True
    return False


# ---------------------------------------------------------------------------
# Signature parser
# ---------------------------------------------------------------------------

# Matches:
#   native void TriggerAddEventUnitDied (trigger t, unitref u);
#   void libMyMap_DoThing ();
#   fixed RandomFixed (fixed min, fixed max);
RE_FUNC_SIG = re.compile(
    r"""
    (?:^|\n)                          # start of line
    (?P<native>native\s+)?
    (?P<ret>(?:[A-Za-z_][\w]*))       # return type
    \s+
    (?P<name>[A-Za-z_][\w]*)          # function name
    \s*\(
    (?P<params>[^)]*)                 # param list (no nested parens in sigs)
    \)
    \s*;                              # require semicolon: signatures end ;
    """,
    re.VERBOSE,
)


def parse_signatures(text):
    """Returns {name: (return_type, [(type, name), ...])}."""
    sigs = {}
    text = strip_comments(text)
    for m in RE_FUNC_SIG.finditer(text):
        ret = m.group("ret")
        name = m.group("name")
        if name in {"if", "while", "for", "return", "include", "const",
                    "static", "struct"}:
            continue
        if ret in {"return", "include", "if", "while"}:
            continue
        params_raw = m.group("params").strip()
        params = []
        if params_raw:
            for p in params_raw.split(","):
                p = p.strip()
                # "fixed lp_min" or "unitref u"
                parts = p.split()
                if len(parts) >= 2:
                    params.append((normalise_type(parts[-2]), parts[-1]))
                elif len(parts) == 1:
                    params.append((normalise_type(parts[0]), "_"))
        sigs[name] = (normalise_type(ret), params)
    return sigs


# Matches `const TYPE NAME = ...;` or `TYPE NAME;` or `TYPE[N] NAME;`
RE_VAR_DECL = re.compile(
    r"""
    (?:^|\n)
    \s*
    (?:(?P<const>const)\s+)?
    (?P<type>[A-Za-z_][\w]*)
    (?:\s*\[\s*[^\]]+\s*\])?          # optional array size
    \s+
    (?P<name>[A-Za-z_][\w]*)
    (?:\s*=\s*[^;]+)?                 # optional initialiser
    \s*;
    """,
    re.VERBOSE,
)


def parse_decls(text, exclude_in_func_bodies=False):
    """Parse `TYPE NAME;` declarations. Returns {name: type}."""
    text = strip_comments(text)
    decls = {}
    # Walk character-by-character to track brace depth so we can exclude
    # locals declared inside function bodies when `exclude_in_func_bodies`.
    pos = 0
    depth = 0
    safe_chunks = []
    chunk_start = 0
    in_string = False
    for i, c in enumerate(text):
        if in_string:
            if c == '"' and text[i - 1] != "\\":
                in_string = False
            continue
        if c == '"':
            in_string = True
            continue
        if c == "{":
            if depth == 0 and exclude_in_func_bodies:
                safe_chunks.append(text[chunk_start:i])
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0 and exclude_in_func_bodies:
                chunk_start = i + 1
    if not exclude_in_func_bodies:
        safe_chunks = [text]
    else:
        safe_chunks.append(text[chunk_start:])
    for chunk in safe_chunks:
        for m in RE_VAR_DECL.finditer(chunk):
            t = normalise_type(m.group("type"))
            n = m.group("name")
            if t in {"return", "include", "if", "while", "for", "void"}:
                continue
            if n in {"if", "while", "for", "return"}:
                continue
            decls[n] = t
    return decls


# ---------------------------------------------------------------------------
# Call-site parser
# ---------------------------------------------------------------------------

# Matches `<identifier>(...)`. We use this to find candidates then walk the
# string to extract the balanced argument list.
RE_CALL_CANDIDATE = re.compile(r"\b([A-Za-z_][\w]*)\s*\(")

# Lines that look like function definitions or control statements – not calls.
RE_FUNC_DEF = re.compile(
    r"^\s*(?:native\s+|const\s+)?[A-Za-z_][\w]*(?:\s*\[\s*\d+\s*\])?\s+"
    r"[A-Za-z_][\w]*\s*\([^)]*\)\s*\{?",
    re.MULTILINE,
)
KEYWORDS = {"if", "while", "for", "switch", "return", "include", "struct"}


def find_calls(text, filepath):
    """Yield (lineno, fn_name, args_list, full_call_text)."""
    text = strip_comments(text)
    masked = mask_strings(text)
    # Skip function-definition headers (we don't want to mis-parse them as
    # calls). Record their character ranges so we can skip identifier matches
    # that land inside them.
    skip_ranges = []
    for m in re.finditer(
        r"^\s*(?:native\s+|const\s+)?(?:[A-Za-z_][\w]*(?:\s*\[\s*[^\]]+\s*\])?)\s+"
        r"([A-Za-z_][\w]*)\s*\(([^)]*)\)\s*(\{|;)",
        masked,
        re.MULTILINE,
    ):
        skip_ranges.append((m.start(), m.end()))
    line_starts = [0]
    for i, c in enumerate(masked):
        if c == "\n":
            line_starts.append(i + 1)
    for m in RE_CALL_CANDIDATE.finditer(masked):
        name = m.group(1)
        if name in KEYWORDS:
            continue
        call_open = m.end() - 1  # position of '('
        # If this is inside a function-definition header, skip.
        if any(s <= m.start() < e for (s, e) in skip_ranges):
            continue
        # Walk balanced parens.
        depth = 1
        i = call_open + 1
        in_str = False
        while i < len(masked) and depth > 0:
            ch = masked[i]
            if in_str:
                if ch == '"':
                    in_str = False
            elif ch == '"':
                in_str = True
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            i += 1
        if depth != 0:
            continue
        args_raw = masked[call_open + 1:i - 1]
        args = split_top_level(args_raw)
        lineno = next(
            (idx + 1 for idx, ls in enumerate(line_starts)
             if idx + 1 == len(line_starts) or line_starts[idx + 1] > m.start()),
            1,
        )
        yield lineno, name, args, text[m.start():i]


def split_top_level(s):
    """Split a string on top-level commas."""
    out = []
    cur = []
    depth = 0
    in_str = False
    for c in s:
        if in_str:
            if c == '"':
                in_str = False
            cur.append(c)
            continue
        if c == '"':
            in_str = True
            cur.append(c)
            continue
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        if c == "," and depth == 0:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(c)
    if cur:
        s2 = "".join(cur).strip()
        if s2:
            out.append(s2)
    return out


# ---------------------------------------------------------------------------
# Argument type inference
# ---------------------------------------------------------------------------

RE_INT_LIT = re.compile(r"^-?\d+$")
RE_FIXED_LIT = re.compile(r"^-?\d+\.\d+$")
RE_STRING_LIT = re.compile(r'^"([^"\\]|\\.)*"$')
RE_IDENT = re.compile(r"^[A-Za-z_][\w]*$")
RE_IDENT_CALL = re.compile(r"^([A-Za-z_][\w]*)\s*\(")


def infer_type(expr, scope, sigs, globals_):
    """Best-effort type inference. Returns a type string, "__undef__" for an
    identifier that should resolve but doesn't, or None when unknown."""
    e = expr.strip()
    if not e:
        return None
    if e == "null":
        return "null"
    if e in ("true", "false"):
        return "bool"
    if RE_STRING_LIT.match(e):
        return "string"
    if RE_FIXED_LIT.match(e):
        return "fixed"
    if RE_INT_LIT.match(e):
        return "int"
    if RE_IDENT.match(e):
        t = scope.get(e) or globals_.get(e)
        if t:
            return t
        # Bare identifier that looks like a constant (c_*) but isn't defined
        # anywhere — almost always a typo (c_allianceIdEnemy etc).
        if e.startswith("c_"):
            return "__undef__"
        return None
    m = RE_IDENT_CALL.match(e)
    if m and e.endswith(")"):
        name = m.group(1)
        sig = sigs.get(name)
        if sig:
            return sig[0]
    # Array / member access -> bail
    return None


# ---------------------------------------------------------------------------
# Per-function-body local scope extraction
# ---------------------------------------------------------------------------

# Matches function definitions with bodies. Captures name + body span.
def iter_function_bodies(text):
    text = strip_comments(text)
    pattern = re.compile(
        r"^(?:native\s+)?"
        r"(?:[A-Za-z_][\w]*(?:\s*\[\s*[^\]]+\s*\])?)\s+"
        r"([A-Za-z_][\w]*)\s*\(([^)]*)\)\s*\{",
        re.MULTILINE,
    )
    for m in pattern.finditer(text):
        depth = 1
        i = m.end()
        while i < len(text) and depth > 0:
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
            i += 1
        yield m.group(1), m.group(2), text[m.end():i - 1]


def parse_param_types(params_raw):
    out = {}
    for p in split_top_level(params_raw):
        parts = p.split()
        if len(parts) >= 2:
            out[parts[-1]] = normalise_type(parts[-2])
    return out


def parse_local_decls(body):
    """Find `TYPE NAME;` declarations inside a function body."""
    out = {}
    # Simple line-by-line scan; ignore statements that look like assignments.
    for line in body.split("\n"):
        line = line.strip()
        if not line or line.startswith("//"):
            continue
        # `TYPE NAME;` or `TYPE NAME = ...;`
        m = re.match(
            r"^(?:const\s+)?([A-Za-z_][\w]*)(?:\s*\[\s*[^\]]+\s*\])?\s+([A-Za-z_][\w]*)\s*(?:=[^;]*)?;",
            line,
        )
        if m:
            t = normalise_type(m.group(1))
            n = m.group(2)
            if t in {"return", "if", "while", "for"}:
                continue
            if n in {"if", "while", "for", "return"}:
                continue
            out[n] = t
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    # Build signature DB
    sigs = {}
    for path in SIG_SOURCES:
        try:
            with open(path, "r", errors="replace") as f:
                sigs.update(parse_signatures(f.read()))
        except FileNotFoundError:
            pass

    # Global decls from header + module top-level + natives (consts).
    globals_ = {}
    for path in SIG_SOURCES:
        try:
            with open(path, "r", errors="replace") as f:
                globals_.update(parse_decls(f.read(), exclude_in_func_bodies=True))
        except FileNotFoundError:
            pass

    # HotS engine-injected constants -- never declared in any .galaxy file
    # we can read (the Galaxy compiler/VM injects them). Without this the
    # validator flags real engine constants as typos.
    for c in (
        "c_gameCatalogUnit", "c_gameCatalogAbil", "c_gameCatalogEffect",
        "c_gameCatalogBehavior", "c_gameCatalogValidator",
        "c_gameCatalogHero", "c_gameCatalogTalent", "c_gameCatalogSkin",
        "c_gameCatalogMount", "c_gameCatalogSound", "c_gameCatalogSoundtrack",
        "c_gameCatalogModel",
    ):
        globals_[c] = "int"

    errors = []
    warnings = []

    for path in RC_FILES:
        with open(path, "r", errors="replace") as f:
            src = f.read()
        for fname, params_raw, body in iter_function_bodies(src):
            scope = parse_param_types(params_raw)
            scope.update(parse_local_decls(body))
            # We re-find calls inside this function body. Lineno is relative
            # to the function – not great, but indicates roughly where.
            body_start = src.find(body)
            for lineno, callname, args, full in find_calls(body, path):
                sig = sigs.get(callname)
                if sig is None:
                    # Skip unknown – could be in a stormmod we don't see.
                    continue
                ret_type, params = sig
                # Variadic / variable-arity natives we don't model – skip.
                if len(args) != len(params):
                    abs_line = src[:body_start].count("\n") + lineno
                    errors.append(
                        f"{os.path.basename(path)}:{abs_line}  "
                        f"{callname}: expected {len(params)} args, got {len(args)}\n"
                        f"    {full[:120]}"
                    )
                    continue
                for i, (arg, (ptype, pname)) in enumerate(zip(args, params)):
                    atype = infer_type(arg, scope, sigs, globals_)
                    if atype is None:
                        continue  # couldn't infer – skip silently
                    if atype == "__undef__":
                        abs_line = src[:body_start].count("\n") + lineno
                        errors.append(
                            f"{os.path.basename(path)}:{abs_line}  "
                            f"{callname}(arg {i + 1} '{pname}'): "
                            f"undefined constant '{arg}'"
                        )
                        continue
                    if not types_compatible(atype, ptype):
                        abs_line = src[:body_start].count("\n") + lineno
                        errors.append(
                            f"{os.path.basename(path)}:{abs_line}  "
                            f"{callname}(arg {i + 1} '{pname}'): "
                            f"expected {ptype}, got {atype}\n"
                            f"    arg: {arg[:80]}"
                        )

    if errors:
        print("Galaxy validator — ERRORS:\n")
        for e in errors:
            print(f"  {e}")
        print(f"\n{len(errors)} error(s).")
        return 1
    print(
        f"Galaxy validator — OK. "
        f"({len(sigs)} signatures, {len(globals_)} globals/consts, "
        f"{len(RC_FILES)} overlay files)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
