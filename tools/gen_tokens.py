#!/usr/bin/env python3
"""Generate the Scshafe.Ui theme singleton (SuiTheme.qml) from @scshafe/ui's token registry.

Pipeline (stdlib only; Node is needed only for --refresh from a checkout):

    scshafe-ui's GitHub Release asset sui-tokens.json (the same schema 1 snapshot)
        -- --refresh --release vX.Y.Z -->  tokens/sui-tokens.json   (committed snapshot)
    @scshafe/ui ./tokens export (lib/tokens.js) or src/tokens.ts
        -- node, --refresh --------------> tokens/sui-tokens.json
    tokens/sui-tokens.json
        -- this script -------------------> src/scshafe_qt/qml/Scshafe/Ui/SuiTheme.qml  (committed)

Usage:
    python tools/gen_tokens.py                             # regenerate SuiTheme.qml from the snapshot
    python tools/gen_tokens.py --refresh --release v0.9.0  # take a scshafe-ui release's snapshot
    python tools/gen_tokens.py --refresh                   # re-read a checkout's registry (Node)
    python tools/gen_tokens.py --check                     # fail if the QML or the snapshot is stale
    python tools/gen_tokens.py --check --release latest    # ... or behind scshafe-ui's latest release

--release TAG (a tag such as v0.9.0, or "latest") downloads the snapshot scshafe-ui
attaches to that GitHub Release (public: no token, no Node, no checkout) and checks it
(schema 1, @scshafe/ui, its registryHash against its tokens, its version against the
tag). With --check it compares the committed snapshot with it by registryHash: the
drift guard CI runs. Exit codes: 0 ok, 1 stale or behind, 2 could not check (no asset,
no network, a malformed asset).

The registry is located with --from DIR, else $SCSHAFE_UI_DIR, else a sibling
checkout ../scshafe-ui. DIR is either a source checkout of scshafe-ui or an
installed package (node_modules/@scshafe/ui). --check compares the snapshot with
the registry when one is found and says it skipped that comparison otherwise
(CI has no scshafe-ui checkout); --require-source turns the
skip into a failure.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT = ROOT / "tokens" / "sui-tokens.json"
MODULE_DIR = ROOT / "src" / "scshafe_qt" / "qml" / "Scshafe" / "Ui"
THEME_QML = MODULE_DIR / "SuiTheme.qml"
QMLDIR = MODULE_DIR / "qmldir"
SINGLETON_LINE = "singleton SuiTheme 1.0 SuiTheme.qml"
PACKAGE_NAME = "@scshafe/ui"
SNAPSHOT_SCHEMA = 1

# --------------------------------------------------------------------------
# Registry extraction (Node)
# --------------------------------------------------------------------------

_NODE_DUMP = r"""
const { pathToFileURL } = await import("node:url");
const m = await import(pathToFileURL(process.argv[1]).href);
process.stdout.write(JSON.stringify({
  tokens: m.SUI_TOKENS,
  reducedMotionDuration: m.SUI_REDUCED_MOTION_DURATION,
}));
"""

TOKEN_KEYS = ("name", "light", "dark", "themed", "category", "role", "description")

# scshafe-ui attaches its snapshot (schema 1) to each GitHub Release (scshafe-ui#14).
RELEASE_REPO = "scshafe/scshafe-ui"
RELEASE_ASSET = "sui-tokens.json"


class GenError(Exception):
    pass


def _node_dump(file: Path) -> dict:
    cmd = ["node", "--no-warnings"]
    if file.suffix == ".ts":
        cmd.append("--experimental-strip-types")
    cmd += ["--input-type=module", "-e", _NODE_DUMP, str(file)]
    try:
        out = subprocess.run(cmd, check=True, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise GenError("node is required to read the registry (--refresh / source check)") from exc
    except subprocess.CalledProcessError as exc:
        raise GenError(f"node could not load {file}:\n{exc.stderr}") from exc
    raw = json.loads(out.stdout)
    tokens = [{key: tok.get(key) for key in TOKEN_KEYS} for tok in raw["tokens"]]
    return {"tokens": tokens, "reducedMotionDuration": raw["reducedMotionDuration"]}


def find_source(explicit: str | None) -> Path | None:
    candidates = [explicit, os.environ.get("SCSHAFE_UI_DIR"), str(ROOT.parent / "scshafe-ui")]
    for cand in candidates:
        if cand and (Path(cand) / "package.json").is_file():
            return Path(cand).resolve()
        if cand == explicit and explicit:
            raise GenError(f"--from {explicit}: no package.json there")
    return None


def read_registry(src: Path) -> dict:
    pkg = json.loads((src / "package.json").read_text())
    if pkg.get("name") != PACKAGE_NAME:
        raise GenError(f"{src} is {pkg.get('name')!r}, not {PACKAGE_NAME}")
    export = pkg.get("exports", {}).get("./tokens", {})
    export_file = export.get("default") if isinstance(export, dict) else export
    files = []
    if export_file and (src / export_file).is_file():
        files.append(src / export_file)
    if (src / "src" / "tokens.ts").is_file():
        files.append(src / "src" / "tokens.ts")
    if not files:
        raise GenError(f"{src}: neither the ./tokens export nor src/tokens.ts exists (build it?)")
    dumps = [_node_dump(f) for f in files]
    if len(dumps) == 2 and dumps[0] != dumps[1]:
        raise GenError(
            f"{files[0]} differs from {files[1]}: the built export is stale; "
            "run `pnpm run build` in scshafe-ui first"
        )
    used = files[0]
    data = dumps[0]
    source = {
        "package": PACKAGE_NAME,
        "version": pkg["version"],
        "file": used.relative_to(src).as_posix(),
        "fileSha256": hashlib.sha256(used.read_bytes()).hexdigest(),
    }
    if (src / ".git").exists():
        try:
            head = subprocess.run(
                ["git", "-C", str(src), "rev-parse", "HEAD"], check=True, capture_output=True, text=True
            ).stdout.strip()
            source["commit"] = head
        except (OSError, subprocess.CalledProcessError):
            pass
    return {
        "schema": SNAPSHOT_SCHEMA,
        "source": source,
        "registryHash": registry_hash(data),
        "reducedMotionDuration": data["reducedMotionDuration"],
        "tokens": data["tokens"],
    }


def registry_hash(data: dict) -> str:
    canonical = {"reducedMotionDuration": data["reducedMotionDuration"], "tokens": data["tokens"]}
    blob = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(blob.encode()).hexdigest()


def load_snapshot() -> dict:
    snap = json.loads(SNAPSHOT.read_text())
    if snap.get("schema") != SNAPSHOT_SCHEMA:
        raise GenError(f"{SNAPSHOT}: unknown schema {snap.get('schema')}")
    if registry_hash(snap) != snap["registryHash"]:
        raise GenError(f"{SNAPSHOT}: registryHash does not match its tokens (hand-edited?)")
    return snap


def dump_snapshot(snap: dict) -> str:
    return json.dumps(snap, indent=2, ensure_ascii=False) + "\n"


# --------------------------------------------------------------------------
# A scshafe-ui release's snapshot (no Node, no checkout)
# --------------------------------------------------------------------------


def release_url(tag: str) -> str:
    if tag == "latest":
        return f"https://github.com/{RELEASE_REPO}/releases/latest/download/{RELEASE_ASSET}"
    return f"https://github.com/{RELEASE_REPO}/releases/download/{tag}/{RELEASE_ASSET}"


def fetch_release_asset(tag: str) -> bytes:
    """The asset's bytes. The repository is public: no credentials are sent."""
    import urllib.error
    import urllib.request

    url = release_url(tag)
    request = urllib.request.Request(url, headers={"User-Agent": "scshafe-qt-gen-tokens"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise GenError(f"{RELEASE_REPO} release {tag} has no {RELEASE_ASSET} ({url})") from exc
        raise GenError(f"downloading {url}: HTTP {exc.code}") from exc
    except (urllib.error.URLError, OSError) as exc:
        raise GenError(f"downloading {url}: {exc}") from exc


def validate_snapshot(snap: object, where: str) -> dict:
    """A schema 1 snapshot of @scshafe/ui whose registryHash matches its tokens."""
    if not isinstance(snap, dict) or snap.get("schema") != SNAPSHOT_SCHEMA:
        found = snap.get("schema") if isinstance(snap, dict) else type(snap).__name__
        raise GenError(f"{where}: not a schema {SNAPSHOT_SCHEMA} snapshot (schema {found!r})")
    source = snap.get("source")
    if not isinstance(source, dict) or source.get("package") != PACKAGE_NAME or not source.get("version"):
        raise GenError(f"{where}: source is not a {PACKAGE_NAME} version")
    tokens = snap.get("tokens")
    if not isinstance(tokens, list) or not tokens:
        raise GenError(f"{where}: no tokens")
    for tok in tokens:
        missing = [k for k in TOKEN_KEYS if not isinstance(tok, dict) or k not in tok]
        if missing:
            raise GenError(f"{where}: token {tok.get('name') if isinstance(tok, dict) else tok!r} lacks {missing}")
    if "reducedMotionDuration" not in snap or registry_hash(snap) != snap.get("registryHash"):
        raise GenError(f"{where}: registryHash does not match its tokens")
    return snap


def read_release(tag: str) -> dict:
    where = f"{RELEASE_REPO} {tag} {RELEASE_ASSET}"
    try:
        snap = json.loads(fetch_release_asset(tag))
    except ValueError as exc:
        raise GenError(f"{where}: not JSON") from exc
    validate_snapshot(snap, where)
    if tag != "latest" and snap["source"]["version"] != tag.removeprefix("v"):
        raise GenError(f"{where}: records version {snap['source']['version']}, not {tag}")
    return snap


# --------------------------------------------------------------------------
# CSS value parsing (shared with the tests)
# --------------------------------------------------------------------------

_HEX = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_RGBA = re.compile(r"^rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*(?:,\s*([\d.]+)\s*)?\)$")
_VAR = re.compile(r"^var\((--sui-[a-z0-9-]+)\)$")
_PX = re.compile(r"^(-?[\d.]+)px$")
_TIME = re.compile(r"^([\d.]+)(ms|s)$")
_PERCENT = re.compile(r"^(-?[\d.]+)%$")
_BEZIER = re.compile(r"^cubic-bezier\(\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*\)$")
_SHADOW = re.compile(r"^(-?[\d.]+)(?:px)?\s+(-?[\d.]+)(?:px)?\s+([\d.]+)(?:px)?(?:\s+(-?[\d.]+)(?:px)?)?\s+(rgba?\(.*\)|#[0-9a-fA-F]+)$")


@dataclass(frozen=True)
class Rgba:
    r: int
    g: int
    b: int
    a: float


@dataclass(frozen=True)
class Shadow:
    x: float
    y: float
    blur: float
    spread: float
    color: Rgba


@dataclass(frozen=True)
class Layers:
    """A layered shadow (CSS `a, b`): its layers, the topmost first."""

    shadows: tuple[Shadow, ...]


@dataclass(frozen=True)
class Ref:
    name: str


def parse_color(value: str) -> Rgba | None:
    value = value.strip()
    if m := _HEX.match(value):
        h = m.group(1)
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return Rgba(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 1.0)
    if m := _RGBA.match(value):
        a = m.group(4)
        return Rgba(int(m.group(1)), int(m.group(2)), int(m.group(3)), float(a) if a is not None else 1.0)
    return None


def _split_layers(value: str) -> list[str]:
    """`a, b` at the top level (commas inside rgba() stay)."""
    parts, depth, start = [], 0, 0
    for i, ch in enumerate(value):
        depth += {"(": 1, ")": -1}.get(ch, 0)
        if ch == "," and depth == 0:
            parts.append(value[start:i])
            start = i + 1
    parts.append(value[start:])
    return [part.strip() for part in parts]


def _parse_shadow(value: str) -> Shadow | None:
    if m := _SHADOW.match(value):
        color = parse_color(m.group(5))
        if color is not None:
            return Shadow(float(m.group(1)), float(m.group(2)), float(m.group(3)), float(m.group(4) or 0), color)
    return None


def parse_value(value: str):
    """Return Ref | Rgba | Shadow | Layers | ("px", n) | ("ms", n) | ("ratio", n) |
    ("bezier", (x1, y1, x2, y2)) | ("string", s)."""
    value = value.strip()
    if m := _VAR.match(value):
        return Ref(m.group(1))
    if (c := parse_color(value)) is not None:
        return c
    if m := _PX.match(value):
        return ("px", _num(m.group(1)))
    if m := _TIME.match(value):
        n = float(m.group(1)) * (1000 if m.group(2) == "s" else 1)
        return ("ms", _num(str(n)))
    if m := _PERCENT.match(value):  # 180% -> 1.8 (a factor)
        return ("ratio", _num(str(float(m.group(1)) / 100)))
    if m := _BEZIER.match(value):
        return ("bezier", tuple(_num(m.group(i)) for i in range(1, 5)))
    if (shadow := _parse_shadow(value)) is not None:
        return shadow
    layers = _split_layers(value)
    if len(layers) > 1 and all(_parse_shadow(layer) is not None for layer in layers):
        return Layers(tuple(_parse_shadow(layer) for layer in layers))
    return ("string", value)


def _num(text: str) -> int | float:
    f = float(text)
    return int(f) if f.is_integer() else f


def qml_name(css_name: str) -> str:
    """--sui-text-strong -> textStrong; --sui-space-2xl -> space2xl."""
    parts = css_name.removeprefix("--sui-").split("-")
    return parts[0] + "".join(p[:1].upper() + p[1:] for p in parts[1:])


# --------------------------------------------------------------------------
# QML rendering
# --------------------------------------------------------------------------


def _fmt_num(n: float) -> str:
    return str(int(n)) if float(n).is_integer() else repr(float(n))


def _qml_color(c: Rgba) -> str:
    if c.a == 1.0:
        return f'"#{c.r:02x}{c.g:02x}{c.b:02x}"'
    return f"Qt.rgba({c.r} / 255, {c.g} / 255, {c.b} / 255, {_fmt_num(c.a)})"


def _qml_type(parsed, by_name: dict, seen=()) -> str:
    if isinstance(parsed, Ref):
        if parsed.name in seen:
            raise GenError(f"reference cycle at {parsed.name}")
        target = by_name[parsed.name]
        return _qml_type(parse_value(target["light"]), by_name, (*seen, parsed.name))
    if isinstance(parsed, Rgba):
        return "color"
    if isinstance(parsed, (Shadow, Layers)):
        return "var"
    kind = parsed[0]
    if kind in ("px", "ms", "ratio"):
        return "int" if isinstance(parsed[1], int) else "real"
    if kind == "bezier":
        return "var"
    return "string"


def _qml_expr(parsed, by_name: dict) -> str:
    if isinstance(parsed, Ref):
        if parsed.name not in by_name:
            raise GenError(f"unknown token reference {parsed.name}")
        return f"theme.{qml_name(parsed.name)}"
    if isinstance(parsed, Rgba):
        return _qml_color(parsed)
    if isinstance(parsed, Shadow):
        return (
            f"({{ offsetX: {_fmt_num(parsed.x)}, offsetY: {_fmt_num(parsed.y)}, "
            f"blur: {_fmt_num(parsed.blur)}, spread: {_fmt_num(parsed.spread)}, "
            f"color: {_qml_color(parsed.color)} }})"
        )
    if isinstance(parsed, Layers):
        return "[" + ", ".join(_qml_expr(layer, by_name)[1:-1] for layer in parsed.shadows) + "]"
    kind, val = parsed
    if kind in ("px", "ms", "ratio"):
        return _fmt_num(val)
    if kind == "bezier":  # ready for `easing.type: Easing.BezierSpline; easing.bezierCurve: ...`
        return "[" + ", ".join(_fmt_num(v) for v in (*val, 1, 1)) + "]"
    return json.dumps(val)


_HEADER = """\
// GENERATED by tools/gen_tokens.py from the {package} token registry. Do not edit:
// change the registry in scshafe-ui, then run `uv run python tools/gen_tokens.py --refresh`.
//
// Source:   {package} {version} ({file}, sha256 {file_sha}){commit}
// Registry: {registry_hash} ({count} tokens)
//
// Every registry token is a property here, named in camelCase without the prefix
// (--sui-text-strong -> textStrong). Themed tokens switch with `dark`; lengths are
// logical pixels (CSS px), durations milliseconds, shadows
// {{ offsetX, offsetY, blur, spread, color }}. `registry` maps CSS names to properties.
pragma Singleton
import QtQuick

QtObject {{
    id: theme

    // ---- Theme selection ------------------------------------------------
    // "system" follows the OS colour scheme (Qt.styleHints.colorScheme);
    // "light" and "dark" pin a theme. Any other value behaves as "system".
    property string mode: "system"
    // The OS scheme, bound to Qt.styleHints.colorScheme. Apps leave it alone; tests
    // assign it to simulate the OS (the offscreen platform always reports Unknown).
    property int systemColorScheme: Qt.styleHints.colorScheme
    readonly property bool systemDark: systemColorScheme === Qt.ColorScheme.Dark
    readonly property bool dark: mode === "dark" || (mode !== "light" && systemDark)
    readonly property string themeName: dark ? "dark" : "light"

    // Reduced motion. Qt (through 6.11) exposes no OS reduced-motion preference
    // (QStyleHints has none; QAccessibilityHints, 6.10+, only has contrastPreference),
    // so the application sets this explicitly; when true every duration is {reduced_ms}.
    property bool reducedMotion: false

    // ---- Provenance -----------------------------------------------------
    readonly property string registryVersion: {version_json}
    readonly property string registryHash: {registry_hash_json}
"""

# --------------------------------------------------------------------------
# NATIVE-ONLY TOKENS (scshafe-qt; not in the @scshafe/ui registry)
# --------------------------------------------------------------------------
# Everything below is defined here, not in the registry: --refresh never
# touches it, `--check` keeps SuiTheme.qml in step with it, and
# tests/test_tokens.py checks it (parity, contrast, distinctness).

# Tint and border strength of a tone (chip, badge, banner, toast). TONE_TINT is
# the web library's TONE_TINT (test/contrast.test.mjs): the strongest tone tint
# that tone text sits on.
TONE_TINT = 0.12
TONE_BORDER = 0.45

# The bucket palette: eight categorical tones for user-defined groups (a mail
# sorter's buckets, labels, projects). Chosen in OKLCH with hues about 45 degrees
# apart (blue 255, teal 195, green 148, olive 112, amber 78, rust 38, rose 355,
# violet 300). `base` is the dot, border (TONE_BORDER) and tint (TONE_TINT)
# colour; `text` is text on that tint. Contracts (tests/test_tokens.py), both
# themes: text >= 4.5:1 on the tint over every surface and selection/hover/tint
# overlay; base >= 3:1 on every surface; bases pairwise distinct (OKLab).
#   name      light (base, text)        dark (base, text)
NATIVE_BUCKETS = (
    ("blue", ("#2f7dd9", "#0053a4"), ("#6dadff", "#96c4ff")),
    ("teal", ("#018a8b", "#045f5f"), ("#03c3c3", "#36d5d5")),
    ("green", ("#108f3b", "#046325"), ("#67c377", "#83d48f")),
    ("olive", ("#7e8205", "#565901"), ("#adb33c", "#c0c661")),
    ("amber", ("#a47204", "#714e04"), ("#db9e2e", "#ebb55a")),
    ("rust", ("#cd5630", "#9c2e00"), ("#f58967", "#fea88d")),
    ("rose", ("#c65085", "#9a265f"), ("#ee83af", "#fea5c8")),
    ("violet", ("#9065d0", "#6a3ea5"), ("#b995f6", "#cdb3ff")),
)

# Monospace family per platform (--sui-mono is a CSS stack; a Qt font takes one
# family). The first installed candidate wins; Linux uses fontconfig's
# `monospace` alias, which resolves to the user's configured monospace face.
MONO_FAMILIES = {
    "macos": ("SF Mono", "Menlo", "Monaco"),
    "windows": ("Cascadia Mono", "Consolas", "Courier New"),
    "linux": ("monospace", "DejaVu Sans Mono", "Noto Sans Mono", "Liberation Mono", "Ubuntu Mono"),
}
MONO_FALLBACK = "monospace"

# Text styles: the variants of SuiText, over the type scale below. The web
# library's Title h1 is "title", h2 "heading", h3 "subheading", h4-h6 "section";
# its Label is "label" and its Description "caption" (components.css). The web
# draws titles in --sui-text; here they take --sui-text-strong, which the
# registry describes as the colour of titles, as the native dialogs and toasts do.
#   size, weight: type-scale properties; tracking: letter spacing in em;
#   caps: uppercase; leading: line height as a multiple of the size (CSS
#   line-height), applied to wrapped text; tone: the default colour role
#   ("strong", "default", "muted"); heading: announced as a heading; mono: monoFamily.
TEXT_STYLES = (
    # name          size            weight              tracking caps  leading tone       heading mono
    ("display",    "fontSize3xl",  "fontWeightStrong", -0.01,   False, 1.25,  "strong",  True,   False),
    ("title",      "fontSize2xl",  "fontWeightStrong", -0.01,   False, 1.25,  "strong",  True,   False),
    ("heading",    "fontSizeLg",   "fontWeightStrong", 0,       False, 1.25,  "strong",  True,   False),
    ("subheading", "fontSizeBase", "fontWeightStrong", 0,       False, 1.25,  "strong",  True,   False),
    ("section",    "fontSizeMd",   "fontWeightStrong", 0.06,    True,  1.25,  "muted",   True,   False),
    ("label",      "fontSizeSm",   "fontWeightStrong", 0.05,    True,  1.5,   "muted",   False,  False),
    ("body",       "fontSizeMd",   "fontWeightNormal", 0,       False, 1.5,   "default", False,  False),
    ("caption",    "fontSizeSm",   "fontWeightNormal", 0,       False, 1.5,   "muted",   False,  False),
    ("small",      "fontSizeXs",   "fontWeightNormal", 0,       False, 1.4,   "muted",   False,  False),
    ("code",       "fontSizeSm",   "fontWeightNormal", 0,       False, 1.5,   "default", False,  True),
)
TEXT_STYLE_KEYS = ("size", "weight", "tracking", "caps", "leading", "tone", "heading", "mono")

_NATIVE_HEAD = """
    // ==== NATIVE-ONLY TOKENS =============================================
    // Not in the @scshafe/ui registry: defined in tools/gen_tokens.py (the
    // NATIVE-ONLY section) and checked by tests/test_tokens.py. Values the web
    // library writes as literals in components.css live here too, so native
    // components share them. Changing one is a scshafe-qt change.

    // ---- Focus, disabled, control metrics ------------------------------
    readonly property int focusRingWidth: 2       // :focus-visible outline width
    readonly property int focusRingOffset: 2      // :focus-visible outline-offset
    readonly property real disabledOpacity: 0.48  // .sui-button:disabled
    readonly property int controlPaddingX: 10     // .sui-button padding
    readonly property int controlPaddingY: 6
    readonly property int controlHeight: 28       // buttons, fields, icon buttons
    readonly property int controlHeightSm: 24     // compact fields and their buttons (list headers)
    readonly property int rowHeight: 30           // sidebar items
    readonly property int listRowHeight: 52       // two-line list rows
    readonly property int chipHeight: 20
    readonly property int badgeHeight: 18
    readonly property int iconSize: 16
    readonly property int iconSizeSm: 12
    readonly property int statusDotSize: 8
    readonly property int splitterHandleWidth: 8  // hit area; the drawn line is 1px
    readonly property int splitterStep: 16        // arrow-key resize step (Shift: x4)
    readonly property int indicatorSize: 16       // checkbox and radio boxes
    readonly property int checkboxRadius: 4
    readonly property int switchWidth: 32
    readonly property int switchHeight: 18
    readonly property int switchThumbSize: 12
    readonly property int sliderTrackHeight: 4
    readonly property int sliderHandleSize: 16
    readonly property int menuMaxHeight: 320      // select popups
    readonly property int menuMinWidth: 160       // menus (.sui-popover min-width)
    readonly property int filterBadgeSize: 14     // the active-filter count on a filter button
    readonly property int progressHeight: 6       // progress bar track
    readonly property int meterThickness: 8       // level meter bar
    readonly property int meterPinSize: 10        // the pinned-level marker's knob
    readonly property int meterPeakHold: 1500     // ms a level meter holds its peak
    readonly property int tableRowHeight: 32      // table rows and header
    readonly property int tableColumnWidth: 120   // a column without a width
    readonly property int tableMinColumnWidth: 48
    readonly property int tableMaxColumnWidth: 960
    readonly property int scrollBarSize: 10       // hit area; the thumb is drawn thinner until hovered
    readonly property real chartLineWidth: 2      // line and area series
    readonly property real chartFillAlpha: 0.18   // area and band fills: the series colour at this
    readonly property int chartPointSize: 6       // scatter points (diameter)
    readonly property int chartTickLength: 4
    readonly property int waveformHandleWidth: 10  // trim handle grip
    readonly property int waveformHandleHeight: 36
    readonly property int waveformHandleReach: 16  // px either side of a trim edge that grab its handle
    readonly property int infoTipSize: 20          // the info button
    readonly property int infoTipMaxWidth: 320     // popover text width (.sui-tooltip max-width)
    readonly property int infoTipDelay: 400        // ms of hover before it opens (HoverCard openDelayMs)
    readonly property int infoTipCloseDelay: 120   // ms after the pointer leaves (HoverCard closeDelayMs)
    // Marks on an accent fill (check marks, radio dots, switch thumbs): the panel
    // (white) on the light theme's dark accent, the page background on the dark
    // theme's light accent; >= 4.5:1 on --sui-accent in both (tests/test_tokens.py).
    readonly property color accentForeground: dark ? bg : panel

    // ---- Layout defaults ------------------------------------------------
    readonly property int sidebarWidth: 232
    readonly property int sidebarMinWidth: 160
    readonly property int sidebarMaxWidth: 400
    readonly property int inspectorWidth: 320
    readonly property int inspectorMinWidth: 240
    readonly property int inspectorMaxWidth: 560
    readonly property int contentMinWidth: 280
    readonly property int dialogWidth: 440
    readonly property int sheetWidth: 400
    readonly property int toastWidth: 360
    readonly property int toastTimeout: 5000      // ms a toast stays (0 = until dismissed)
    readonly property int sidebarRevealSize: 24   // the hidden sidebar's hot zone (a square at the content's top-left)
    readonly property int sidebarRevealDelay: 150 // ms in the hot zone before the sidebar slides in
    readonly property int sidebarHideDelay: 400   // ms after the pointer leaves before it slides away

    // ---- Type scale (pixel sizes the stylesheets use) and weights -------
    readonly property int fontSizeXs: 11
    readonly property int fontSizeSm: 12
    readonly property int fontSizeMd: 13
    readonly property int fontSizeBase: 14
    readonly property int fontSizeLg: 16
    readonly property int fontSizeXl: 18
    readonly property int fontSize2xl: 20
    readonly property int fontSize3xl: 24
    readonly property int fontWeightNormal: Font.Normal
    readonly property int fontWeightStrong: Font.DemiBold  // 600
    readonly property int fontWeightBold: Font.Bold        // 700

    // ---- Text styles (SuiText `variant`) --------------------------------
    // size and weight from the type scale; tracking: letter spacing in em (x size
    // = pixels); caps: uppercase; leading: line height as a multiple of the size
    // (CSS line-height), for wrapped text; tone: the default colour role;
    // heading: announced as a heading; mono: monoFamily. Web: .sui-title-h1 =
    // title, h2 = heading, h3 = subheading, h4-h6 = section, .sui-label = label,
    // .sui-description = caption.
    readonly property var textStyles: ({
{text_styles}
    })
    readonly property var textVariants: [{text_variants}]
    // The style of `variant`; an unknown variant is body.
    function textStyle(variant) {
        return textStyles[variant] !== undefined ? textStyles[variant] : textStyles.body
    }
    // Text colour by role: "strong" | "muted" | "accent" | "default" (--sui-text) |
    // a status or bucket tone (its text colour, SuiTheme.toneText).
    function textColor(tone) {
        switch (tone) {
        case "strong": return textStrong
        case "muted": return muted
        case "accent": return accent
        default: return toneText(tone)
        }
    }

    // ---- Monospace face ---------------------------------------------------
    // --sui-mono is a CSS stack; Qt takes one family. `monoFamily` is the first
    // installed candidate for the platform (assign it to override):
{mono_doc}
    readonly property string platformName: Qt.platform.os === "osx" || Qt.platform.os === "macos" ? "macos"
        : Qt.platform.os === "windows" ? "windows" : "linux"
    readonly property var monoCandidates: ({mono_map})[platformName]
    property string monoFamily: _firstInstalled(monoCandidates, {mono_fallback})

    // ---- Tones ------------------------------------------------------------
    // A tone is "neutral" | "info" | "ok" | "warn" | "danger", a bucket
    // "bucket1".."bucket{bucket_count}" (or its number), or a registry tone name
    // ("green", "blue", "yellow", "orange", "red", "purple").
    // toneBase: dot / border / tint colour; toneText: text on toneFill.
    readonly property real toneTint: {tone_tint}     // fill under tone text (contrast-checked)
    readonly property real toneBorderAmount: {tone_border}
    readonly property var statusTones: ["neutral", "info", "ok", "warn", "danger"]

    // ---- Bucket palette ({bucket_count} categorical tones) --------------------------
"""

_NATIVE_TAIL = """
    function bucketNumber(tone) {
        if (typeof tone === "number")
            return tone >= 1 && tone <= bucketCount ? Math.floor(tone) : 0
        const m = /^bucket([0-9]+)$/.exec(String(tone))
        const n = m ? Number(m[1]) : 0
        return n >= 1 && n <= bucketCount ? n : 0
    }
    function toneBase(tone) {
        const b = bucketNumber(tone)
        if (b > 0)
            return bucketColors[b - 1]
        switch (tone) {
        case "info": case "blue": return toneBlue
        case "ok": case "green": return toneGreen
        case "warn": case "yellow": return toneYellow
        case "orange": return toneOrange
        case "danger": case "red": return toneRed
        case "purple": return tonePurple
        default: return muted
        }
    }
    function toneText(tone) {
        const b = bucketNumber(tone)
        if (b > 0)
            return bucketTextColors[b - 1]
        switch (tone) {
        case "info": case "blue": return toneBlueText
        case "ok": case "green": return toneGreenText
        case "warn": case "yellow": return toneYellowText
        case "orange": return toneOrangeText
        case "danger": case "red": return toneRedText
        case "purple": return tonePurpleText
        default: return text
        }
    }
    function isNeutral(tone) {
        return bucketNumber(tone) === 0 && ["info", "ok", "warn", "danger", "blue", "green",
                                            "yellow", "orange", "red", "purple"].indexOf(tone) < 0
    }
    // The fill under tone text: the tone at toneTint, or --sui-tint for neutral.
    function toneFill(tone) {
        return isNeutral(tone) ? tint : alpha(toneBase(tone), toneTint)
    }
    function toneBorder(tone) {
        return isNeutral(tone) ? line : alpha(toneBase(tone), toneBorderAmount)
    }
    // Health dots: "ok" | "held" | "failing" | "none".
    function statusColor(status) {
        switch (status) {
        case "ok": return ok
        case "held": return toneYellow
        case "failing": return toneRed
        default: return "transparent"
        }
    }

    // `color` at `amount` of its opacity: CSS color-mix(in srgb, c N%, transparent).
    function alpha(c, amount) {
        return Qt.rgba(c.r, c.g, c.b, c.a * amount)
    }

    function _firstInstalled(candidates, fallback) {
        const installed = Qt.fontFamilies().map(f => f.toLowerCase())
        for (const family of candidates) {
            if (family === "monospace" || installed.indexOf(family.toLowerCase()) >= 0)
                return family
        }
        return fallback
    }
}
"""


def _text_style_value(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):  # a type-scale property, or a tone role
        return value if value.startswith("font") else json.dumps(value)
    return _fmt_num(value)


def render_native() -> str:
    mono_doc = "\n".join(
        f"    //   {plat}: {', '.join(fams)}" for plat, fams in MONO_FAMILIES.items()
    ) + f"\n    //   fallback: {MONO_FALLBACK}"
    mono_map = "{ " + ", ".join(
        f"{plat}: [{', '.join(json.dumps(f) for f in fams)}]" for plat, fams in MONO_FAMILIES.items()
    ) + " }"
    width = max(len(s[0]) for s in TEXT_STYLES)
    text_styles = ",\n".join(
        f"        {name + ':':<{width + 1}} {{ "
        + ", ".join(
            f"{key}: {_text_style_value(value)}"
            for key, value in zip(TEXT_STYLE_KEYS, style, strict=True)
        )
        + " }"
        for name, *style in TEXT_STYLES
    )
    out = [
        _NATIVE_HEAD.replace("{text_styles}", text_styles)
        .replace("{text_variants}", ", ".join(json.dumps(s[0]) for s in TEXT_STYLES))
        .replace("{mono_doc}", mono_doc)
        .replace("{mono_map}", mono_map)
        .replace("{mono_fallback}", json.dumps(MONO_FALLBACK))
        .replace("{tone_tint}", _fmt_num(TONE_TINT))
        .replace("{tone_border}", _fmt_num(TONE_BORDER))
        .replace("{bucket_count}", str(len(NATIVE_BUCKETS)))
    ]
    for i, (name, (lbase, ltext), (dbase, dtext)) in enumerate(NATIVE_BUCKETS, start=1):
        for value in (lbase, ltext, dbase, dtext):
            if parse_color(value) is None:
                raise GenError(f"bucket {name}: {value!r} is not a colour")
        out.append(f"    // bucket{i}: {name}\n")
        out.append(f'    readonly property color bucket{i}: dark ? "{dbase}" : "{lbase}"\n')
        out.append(f'    readonly property color bucket{i}Text: dark ? "{dtext}" : "{ltext}"\n')
    n = len(NATIVE_BUCKETS)
    out.append(f"    readonly property int bucketCount: {n}\n")
    out.append(
        "    readonly property var bucketNames: ["
        + ", ".join(json.dumps(b[0]) for b in NATIVE_BUCKETS)
        + "]\n"
    )
    out.append(
        "    readonly property var bucketColors: [" + ", ".join(f"bucket{i}" for i in range(1, n + 1)) + "]\n"
    )
    out.append(
        "    readonly property var bucketTextColors: ["
        + ", ".join(f"bucket{i}Text" for i in range(1, n + 1))
        + "]\n"
    )
    out.append(_NATIVE_TAIL)
    return "".join(out)


def render_qml(snap: dict) -> str:
    tokens = snap["tokens"]
    by_name = {t["name"]: t for t in tokens}
    src = snap["source"]
    commit = f", commit {src['commit'][:12]}" if src.get("commit") else ""
    reduced = parse_value(snap["reducedMotionDuration"])
    if not (isinstance(reduced, tuple) and reduced[0] == "ms"):
        raise GenError(f"reducedMotionDuration {snap['reducedMotionDuration']!r} is not a time")
    out = [
        _HEADER.format(
            package=src["package"],
            version=src["version"],
            file=src["file"],
            file_sha=src["fileSha256"][:16],
            commit=commit,
            registry_hash=snap["registryHash"],
            count=len(tokens),
            reduced_ms=_fmt_num(reduced[1]),
            version_json=json.dumps(src["version"]),
            registry_hash_json=json.dumps(snap["registryHash"]),
        )
    ]
    section = None
    for tok in tokens:
        cat = tok["category"]
        if cat != section:
            section = cat
            out.append(f"\n    // ---- {cat} " + "-" * max(4, 66 - len(cat)) + "\n")
        name = qml_name(tok["name"])
        light, dark = parse_value(tok["light"]), parse_value(tok["dark"])
        typ = _qml_type(light, by_name)
        if _qml_type(dark, by_name) != typ:
            raise GenError(f"{tok['name']}: light and dark values have different types")
        lexpr, dexpr = _qml_expr(light, by_name), _qml_expr(dark, by_name)
        if tok["name"] == "--sui-duration":
            expr = f"reducedMotion ? {_fmt_num(reduced[1])} : {lexpr}"
        elif lexpr == dexpr:
            expr = lexpr
        else:
            expr = f"dark ? {dexpr} : {lexpr}"
        out.append(f"    // {tok['name']}: {tok['description']}\n")
        out.append(f"    readonly property {typ} {name}: {expr}\n")
    out.append("\n    // CSS custom property -> property name, for tooling and tests.\n")
    out.append("    readonly property var registry: ({\n")
    out.append(",\n".join(f'        "{t["name"]}": "{qml_name(t["name"])}"' for t in tokens))
    out.append("\n    })\n")
    out.append(render_native())
    return "".join(out)


def _rel(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def check_qmldir() -> list[str]:
    lines = QMLDIR.read_text().splitlines() if QMLDIR.is_file() else []
    if SINGLETON_LINE not in lines:
        return [f"{_rel(QMLDIR)} lacks `{SINGLETON_LINE}`"]
    return []


def check_against_checkout(snap: dict, explicit: str | None, require: bool) -> list[str]:
    src = find_source(explicit)
    if src is None:
        msg = "registry source not found (no --from, $SCSHAFE_UI_DIR or ../scshafe-ui)"
        if require:
            return [msg]
        print(f"note: {msg}; snapshot-vs-registry comparison skipped")
        return []
    live = read_registry(src)
    if live["registryHash"] != snap["registryHash"] or live["source"]["version"] != snap["source"]["version"]:
        return [
            f"snapshot is stale: {src} is {live['source']['version']} {live['registryHash']}, "
            f"snapshot has {snap['source']['version']} {snap['registryHash']}: run --refresh"
        ]
    print(f"registry {src} matches the snapshot ({live['source']['version']}, {live['registryHash']})")
    return []


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="fail if generated files are stale")
    mode.add_argument("--refresh", action="store_true", help="re-read the registry into the snapshot")
    ap.add_argument("--from", dest="source", metavar="DIR", help="scshafe-ui checkout or installed package")
    ap.add_argument("--require-source", action="store_true", help="with --check: fail if no registry is found")
    ap.add_argument("--release", metavar="TAG",
                    help=f"a {RELEASE_REPO} release tag (v0.9.0) or 'latest': --refresh takes its {RELEASE_ASSET}, "
                         "--check compares the snapshot with it by registryHash")
    args = ap.parse_args(argv)
    if args.release and args.source:
        ap.error("--release and --from are two sources: pass one")

    try:
        if args.refresh and args.release:
            snap = read_release(args.release)
            SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
            SNAPSHOT.write_text(dump_snapshot(snap))
            THEME_QML.write_text(render_qml(snap))
            print(f"refreshed from {RELEASE_REPO} {args.release} ({snap['source']['version']}, "
                  f"{len(snap['tokens'])} tokens, {snap['registryHash']})")
            for problem in check_qmldir():
                print(f"warning: {problem}", file=sys.stderr)
            return 0
        if args.refresh:
            src = find_source(args.source)
            if src is None:
                raise GenError("no registry found: pass --from DIR or set SCSHAFE_UI_DIR")
            snap = read_registry(src)
            SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
            SNAPSHOT.write_text(dump_snapshot(snap))
            THEME_QML.write_text(render_qml(snap))
            print(f"refreshed from {src} ({snap['source']['version']}, {len(snap['tokens'])} tokens)")
            for problem in check_qmldir():
                print(f"warning: {problem}", file=sys.stderr)
            return 0

        snap = load_snapshot()
        expected = render_qml(snap)
        if not args.check:
            THEME_QML.write_text(expected)
            print(f"wrote {_rel(THEME_QML)} ({len(snap['tokens'])} tokens)")
            return 0

        problems = check_qmldir()
        if not THEME_QML.is_file() or THEME_QML.read_text() != expected:
            problems.append(f"{_rel(THEME_QML)} is stale: run `uv run python tools/gen_tokens.py`")
        if args.release:  # the drift guard: the release's snapshot, by registryHash
            rel = read_release(args.release)
            ours, theirs = snap["source"]["version"], rel["source"]["version"]
            if rel["registryHash"] != snap["registryHash"]:
                problems.append(
                    f"snapshot is behind {RELEASE_REPO} {args.release}: it has {theirs} {rel['registryHash']}, "
                    f"the snapshot {ours} {snap['registryHash']}: run "
                    f"`uv run python tools/gen_tokens.py --refresh --release v{theirs}`"
                )
            else:
                same = "" if theirs == ours else f" (the snapshot records {ours}; the registry is unchanged)"
                print(f"release {RELEASE_REPO} {theirs} matches the snapshot ({rel['registryHash']}){same}")
        else:  # without --release: a local checkout's registry, when one is found
            problems += check_against_checkout(snap, args.source, args.require_source)
        if problems:
            for p in problems:
                print(f"error: {p}", file=sys.stderr)
            return 1
        print(f"ok: SuiTheme.qml is current ({len(snap['tokens'])} tokens, {snap['registryHash']})")
        return 0
    except GenError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
