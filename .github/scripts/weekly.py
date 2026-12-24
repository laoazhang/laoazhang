"""Render the contribution calendar and select today's artwork for the README."""
from datetime import datetime
import json
from pathlib import Path
from shutil import copyfile
import sys
from zoneinfo import ZoneInfo

MODES = ("github-contribution-grid-snake", "courier", "rally", "orbit",
         "pulse", "bubbles", "tiles")
LEVELS = ("NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE")


def render(weeks, mode, dark):
    palette = (("#161b22", "#0e4429", "#006d32", "#26a641", "#39d353") if dark else
               ("#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"))
    ink = "#c9d1d9" if dark else "#475569"
    accent = ("#bb9aff", "#ffbd65", "#58ceff", "#ff8087", "#54dfce", "#ff8acd") if dark else (
        "#7340d5", "#ce5500", "#0075ba", "#d33142", "#008679", "#c32784")
    color = accent[MODES.index(mode) - 1]
    width = len(weeks) * 18 + 28
    cells = {}
    total = 0
    for col, week in enumerate(weeks):
        for day in week["contributionDays"]:
            total += day["contributionCount"]
            cells[23 + col * 18, 39 + day["weekday"] * 18] = LEVELS.index(day["contributionLevel"])

    # Sweep from left to right. On busy calendars, clear nearby cells together.
    active = sorted(p for p in cells if cells[p])
    stride = max(1, (len(active) + 39) // 40)
    groups = [active[i:i + stride] for i in range(0, len(active), stride)]
    duration = max(6, len(groups) * .65 + 2)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="196" viewBox="0 0 {width} 196">',
           f'<title>{mode.title()} · {total} contributions</title>',
           f'<g font-family="monospace" font-size="13" font-weight="bold">',
           f'<text x="15" y="18" fill="{color}">{mode.upper()}</text>',
           f'<text x="{width-15}" y="18" text-anchor="end" fill="{ink}">{total} contributions</text></g>']

    def animation(attr, frames):
        times, values = zip(*frames)
        keys = ";".join(f"{t / duration:.6f}" for t in times)
        tag = 'animateTransform type="translate"' if attr == "transform" else "animate"
        return (f'<{tag} attributeName="{attr}" dur="{duration:g}s" repeatCount="indefinite" '
                f'keyTimes="{keys}" values="{";".join(map(str, values))}"/>')

    def move(frames):
        return animation("transform", [(t, f"{x:g} {y:g}") for t, x, y in frames])

    def square(x, y, fill):
        return f'<rect x="{x-7}" y="{y-7}" width="14" height="14" rx="3" fill="{fill}"/>'

    for x, y in cells:
        svg.append(square(x, y, palette[0]))
    effects = []
    path = []
    for i, group in enumerate(groups):
        hit = 1 + i * .65
        x, y = group[0]
        fade = animation("opacity", [(0, 1), (hit, 1), (hit+.14, 0),
                                     (duration-.65, 0), (duration-.15, 1), (duration, 1)])
        svg.append('<g>' + fade + ''.join(square(a, b, palette[cells[a, b]]) for a, b in group) + '</g>')
        flash = animation("opacity", [(0, 0), (hit-.01, 0), (hit, 1), (hit+.34, 0), (duration, 0)])
        radius = animation("r", [(0, 3), (hit, 3), (hit+.34, 19), (duration, 19)])
        effects.append(f'<circle cx="{x}" cy="{y}" r="3" opacity="0" stroke-width="3" '
                       f'stroke="{color}" fill="none">{flash}{radius}</circle>')
        if mode == "pulse":
            effects.append(f'<path d="M{x-24} {y}h48 M{x} {y-24}v48" opacity="0" '
                           f'stroke="{color}" stroke-width="6">{flash}</path>')
        if mode in ("courier", "pulse"):
            path.append((hit, x, y))
        elif mode == "rally":
            nx = groups[i+1][0][0] if i+1 < len(groups) else width-24
            path.extend([(hit, x, y), (hit+.325, (x+nx)/2, 169)])
        else:
            # The launcher stays under the target until its shot lands.
            path.extend([(hit-.32, x, 177), (hit, x, 177)])
            start = 4 if mode == "tiles" else 165
            shot = {"orbit": '<path d="M0 -7v14" stroke="currentColor" stroke-width="4" stroke-linecap="round"/>',
                    "bubbles": '<circle r="7"/><circle cx="-2" cy="-2" r="2" fill="white"/>',
                    "tiles": '<rect x="-7" y="-7" width="14" height="14" rx="2"/><rect x="-7" y="-23" width="14" height="14" rx="2"/>'}[mode]
            motion = move([(0,x,start), (hit-.32,x,start), (hit,x,y), (duration,x,y)])
            show = animation("opacity", [(0,0), (hit-.33,0), (hit-.32,1), (hit,1), (hit+.04,0), (duration,0)])
            effects.append(f'<g opacity="0">{motion}{show}{shot}</g>')

    if path:
        svg.append(f'<g color="{color}" fill="{color}">')
        if mode == "tiles":
            svg.append(f'<clipPath id="grid"><rect y="26" width="{width}" height="140"/></clipPath>')
            svg.append('<g clip-path="url(#grid)">')
        svg.extend(effects)
        if mode == "tiles":
            svg.append('</g>')
        if mode == "rally":
            paddle = [(t,x,177) for t,x,y in path if y == 169]
            slide = move([(0,24,177), *paddle, (duration,24,177)])
            svg.append(f'<g>{slide}<rect x="-22" y="-4" width="44" height="8" rx="4"/></g>')
        if mode != "tiles":
            actor = {
                "courier": '<path d="M-11 0 0 -10 12 0 0 10Z"/><circle r="4" fill="white"/>',
                "pulse": '<circle r="9"/><path d="M-5 0h10M0 -5v10" stroke="white" stroke-width="3"/>',
                "rally": '<circle r="6"/>',
                "orbit": '<path d="M0 -15 15 8 4 5 0 10 -4 5 -15 8Z"/><circle r="3" fill="white"/>',
                "bubbles": '<rect x="-6" y="-14" width="12" height="16"/><circle r="10"/>'
            }[mode]
            home = (24, 169 if mode == "rally" else path[0][2])
            motion = move([(0,*home), *path, (duration,*home)])
            svg.append(f'<g>{motion}{actor}</g>')
        svg.append('</g>')
    return ''.join(svg) + '</svg>\n'


def publish(weeks, weekday, out):
    if not weeks or not any(w["contributionDays"] for w in weeks):
        raise ValueError("Missing contribution calendar")
    for dark in (False, True):
        suffix = "-dark.svg" if dark else ".svg"
        for mode in MODES[1:]:
            (out / (mode + suffix)).write_text(render(weeks, mode, dark), encoding="utf-8")
        copyfile(out / (MODES[weekday] + suffix), out / ("activity" + suffix))


if __name__ == "__main__":
    calendar = json.load(sys.stdin)["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    publish(calendar["weeks"], datetime.now(ZoneInfo("Asia/Shanghai")).weekday(), Path("dist"))
