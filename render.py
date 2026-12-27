#!/usr/bin/env python3

import os, re, subprocess, sys
from pathlib import Path
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

W, H = 1200, 800
X0, Y0, CW, LH = 26, 24, 11.25, 23.5  # cell grid of the old VHS render
SIZE, BASE = 18, 18                   # font size, baseline inside a cell
COLS = 102                            # keeps the same Top Languages wrapping
BG, FG, PROMPT, CURSOR = "#191925", "#a9b1d6", "#5a56e0", "#c2d4f6"
FONT = os.environ.get("FONT", str(Path.home() / ".local/share/fonts/JetBrainsMonoNerdFontMono-Regular.ttf"))
CAPS = {"\ue0b6", "\ue0b4"}  # pill ends, drawn to fill the cell exactly


def parse(text):
    # ANSI text -> list of rows of (char, fg, bg). Handles only what git-fetch.sh emits.
    rows, row, col, fg, bg = [], [], 0, FG, None
    for token in re.findall(r"\x1b\[[0-9;]*m|.", text, re.S):
        if len(token) > 1:
            n = [int(v or 0) for v in token[2:-1].split(";")]
            while n:
                c = n.pop(0)
                if c == 0: fg, bg = FG, None
                elif c == 39: fg = FG
                elif c == 49: bg = None
                elif c in (38, 48):
                    rgb = "#%02x%02x%02x" % tuple(n[1:4]); del n[:4]
                    if c == 38: fg = rgb
                    else: bg = rgb
        elif token == "\n":
            rows.append(row); row, col = [], 0
        elif token == "\r":
            col = 0
        else:
            row[col:col + 1] = [(token, fg, bg)]; col += 1
    rows.append(row)
    return rows


def draw(rows):
    font = TTFont(FONT)
    glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
    scale = SIZE / font["head"].unitsPerEm
    defs, back, front = {}, [], []
    for y, row in enumerate(rows):
        top = Y0 + y * LH
        x = 0
        while x < len(row):  # merge equal backgrounds into one rect: no seams
            end, bg = x + 1, row[x][2]
            while end < len(row) and row[end][2] == bg: end += 1
            if bg: back.append(f'<rect x="{X0 + x * CW:g}" y="{top:g}" width="{(end - x) * CW:g}" height="{LH:g}" fill="{bg}"/>')
            x = end
        for x, (ch, fg, _) in enumerate(row):
            left = X0 + x * CW
            if ch == " ": continue
            if ch in CAPS:
                edge, sweep, lap = (left + CW, 0, 1) if ch == "\ue0b6" else (left, 1, -1)  # 1px lap hides the seam
                front.append(f'<path d="M{edge:g} {top:g}a{CW:g} {LH / 2:g} 0 0 {sweep} 0 {LH:g}h{lap}v{-LH:g}z" fill="{fg}"/>')
                continue
            name = cmap.get(ord(ch))
            if not name: sys.exit(f"no glyph for U+{ord(ch):04X}")
            gid = f"u{ord(ch):x}"
            if gid not in defs:
                pen = SVGPathPen(glyphs, lambda v: f"{v:g}")
                glyphs[name].draw(pen)
                defs[gid] = f'<path id="{gid}" d="{pen.getCommands()}"/>'
            front.append(f'<use href="#{gid}" fill="{fg}" transform="translate({left:g} {top + BASE:g}) scale({scale:g} {-scale:g})"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n'
            f'<defs>{"".join(defs.values())}</defs>\n<rect width="{W}" height="{H}" fill="{BG}"/>\n'
            + "\n".join(back + front) + "\n</svg>\n")


def main():
    env = dict(os.environ, COLUMNS=str(COLS), TERM="xterm-256color")
    out = subprocess.run(["bash", "git-fetch.sh"], env=env, capture_output=True, check=True, timeout=120).stdout.decode()
    prompt = f"\x1b[38;2;90;86;224m>\x1b[0m "
    rows = parse(f"{prompt}bash git-fetch.sh\n{out}{prompt}")
    cursor = f'<rect x="{X0 + 2 * CW:g}" y="{Y0 + (len(rows) - 1) * LH:g}" width="{CW:g}" height="{LH:g}" fill="{CURSOR}"/>\n</svg>'
    Path("profile.svg").write_text(draw(rows).replace("</svg>", cursor), encoding="utf-8")


if __name__ == "__main__":
    main()
