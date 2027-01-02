"""Convert Platane contribution SVGs into growing, collision-free snake loops."""
import re
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

def grow(source):
    root = ET.fromstring(source)
    style = next(e.text for e in root if e.tag.endswith('style'))
    colors = dict(re.findall(r'--(c[0-4]|ce|cs):([^;}]+)', style))
    levels = dict(re.findall(r'\.c\.(\w+)\{fill:var\(--(c[1-4])\)', style))
    cells = {}
    for e in root:
        classes = e.get('class', '').split()
        if classes and classes[0] == 'c':
            pos = (int(e.get('x')) + 6, int(e.get('y')) + 6)
            cells[pos] = levels[classes[1]] if len(classes)>1 else 'ce'
    if not cells:
        raise ValueError('No contribution cells found')

    return render(cells, colors)


def render(cells, colors):
    xs = sorted({x for x, y in cells}, reverse=True)
    ys = sorted({y for x, y in cells})
    food = {p for p in cells if cells[p] != 'ce'}
    width = xs[0] + 8
    # Start with four segments above the calendar. Skip vertical sweeps
    # when the current row covers all active days in a week.
    route = [(x, -8) for x in xs[3::-1]]
    y = ys[0]
    for x in xs:
        route.append((x, y))
        targets = [v for v in ys if (x, v) in food]
        if any(v != y for v in targets):
            sweep = ys if y == ys[0] else ys[::-1]
            route.extend((x, v) for v in sweep[1:])
            y = sweep[-1]
    return animate(route, cells, colors, food, width)


def animate(route, cells, colors, food, width):
    assert len(set(route)) == len(route) and food <= set(route)
    # All parts share one clock. Hold the tail on each bite.
    distance = [0]
    clock = [0]
    tails = [0]
    bites = {}
    for i in range(1, len(route)):
        x, y = route[i]
        a, b = route[i-1]
        distance.append(distance[-1] + abs(x-a) + abs(y-b))
        if i < 4:
            continue
        eating = (x, y) in food
        clock.append(clock[-1] + (175 if eating else 94))
        tails.append(tails[-1] + (0 if eating else 1))
        if eating:
            bites[x, y] = clock[-1]
            clock.append(clock[-1] + 185)
            tails.append(tails[-1])
        assert i - tails[-1] == 3 + len(bites)
    duration = clock[-1] + 1550
    css, art = [], []

    def motion(name, prop, keys, timing='linear'):
        frames = dict(keys)
        frames[duration] = list(frames.values())[-1]
        rules = ''.join(f'{100*t/duration:.6f}%{{{prop}:{value}}}'
                        for t, value in frames.items())
        css.append(f'@keyframes {name}{{{rules}}}')
        return f'{name} {duration}ms {timing} infinite'

    def group(animation, shapes):
        return f'<g style="animation:{animation}">{shapes}</g>'

    for (x, y), level in cells.items():
        art.append(f'<rect x="{x-6}" y="{y-6}" width="12" height="12" rx="3" fill="{colors["ce"]}"/>')
    progress = [(0, 'scaleX(0)')]
    jaw, joy, pop = [(0, 0)], [(0, 0)], [(0, 'scale(1)')]
    for k, ((x, y), t) in enumerate(bites.items(), 1):
        color = colors[cells[x, y]]
        shrink = motion(f'food{k}', 'transform', [(0,'scale(1)'), (t-130,'scale(1)'),
                                                 (t-85,'scale(1.18)'), (t,'scale(0)')])
        tile = f'<rect x="-6" y="-6" width="12" height="12" rx="3" fill="{color}"/>'
        art.append(f'<g transform="translate({x} {y})">{group(shrink, tile)}</g>')
        progress.append((t, f'scaleX({k/len(food):.6f})'))
        jaw.extend([(t-135,0), (t-85,1), (t,1), (t+35,0)])
        joy.extend([(t+15,0), (t+45,1), (t+165,1), (t+210,0)])
        pop.extend([(t-120,'scale(1)'), (t-35,'scale(.94,1.08)'),
                    (t+45,'scale(1.17,.96)'), (t+115,'scale(1.04,1.1)'), (t+195,'scale(1)')])

    bar = motion('score','transform',progress,'steps(1,end)')
    art.append(f'<rect y="144" width="{width}" height="7" rx="3.5" fill="{colors["ce"]}"/>')
    art.append(group(bar, f'<rect y="144" width="{width}" height="7" rx="3.5" fill="{colors["c3"]}"/>'))

    heads = [3]
    for i in range(4, len(route)):
        heads.append(i)
        if route[i] in food:
            heads.append(i)
    frames = list(zip(clock, tails, heads, strict=True))
    track = 'M' + ' '.join(f'{x},{y}' for x,y in route)
    # Sliding strokes with staggered starts taper the last two segments.
    for j, (inset, size, color) in enumerate([
            (0, 2.5, '#9857ee'), (5, 5, '#9857ee'), (12, 8, '#9351ef'),
            (21, 11, '#7535d9'), (26, 12, '#5926ae'), (26, 9, 'url(#scales)')]):
        offset = motion(f'tail{j}', 'stroke-dashoffset',
                        [(t, f"{-distance[a]-inset}px") for t,a,b in frames])
        length = motion(f'body{j}', 'stroke-dasharray',
                        [(t, f'{distance[b]-distance[a]-inset}px 20000px') for t,a,b in frames])
        art.append(f'<path d="{track}" fill="none" stroke="{color}" stroke-width="{size}" '
                   f'stroke-linecap="round" stroke-linejoin="round" style="animation:{offset},{length}"/>')

    travel = motion('travel', 'transform', [
        (t, f'translate({route[b][0]}px,{route[b][1]}px)') for t,a,b in frames])
    def expression(name, keys, shapes, inverse=False):
        return group(motion(name, 'opacity', [(t, 1-v if inverse else v) for t,v in keys]), shapes)

    face = """<rect x="-15" y="-13" width="30" height="26" rx="12" fill="url(#plum)" stroke="#54239b" stroke-width="1.5"/>
    <ellipse cy="6" rx="11" ry="6" fill="#ffddbe"/>
    <path d="M-10 -8Q-7 -11 -3 -10" fill="none" stroke="#ebd7ff" stroke-width="2" stroke-linecap="round"/>
    <g fill="#ff91bb"><ellipse cx="-10" cy="3" rx="3" ry="1.8"/><ellipse cx="10" cy="3" rx="3" ry="1.8"/></g>"""
    eyes = ''.join(f'<g transform="translate({x} -3)"><ellipse rx="4.5" ry="5" fill="white"/>'
                   '<circle cy=".6" r="3.1" fill="#24123e"/><circle cx="-1" cy="-.6" r="1.15" fill="white"/></g>'
                   for x in (-6,6))
    face += expression('eyes', joy, eyes, True)
    face += expression('delight', joy, '<path d="M-10 -2Q-6 -9 -2 -2M2 -2Q6 -9 10 -2" fill="none" stroke="#281344" stroke-width="2.6" stroke-linecap="round"/>')
    face += expression('smile', jaw, '<path d="M-5 4Q0 11 5 4" fill="none" stroke="#351446" stroke-width="2" stroke-linecap="round"/>', True)
    face += expression('bite', jaw, '<ellipse cy="6" rx="6" ry="5" fill="#391335"/><ellipse cy="8" rx="4" ry="2" fill="#ff6596"/>')
    flick = [(0, 0)]
    for t in range(0, duration - 300, 100):
        if (not flick[-1][0] or t - flick[-1][0] > 1400) and all(abs(t + 120 - bite) > 305 for bite in bites.values()):
            flick.extend([(t, 0), (t+65, 1), (t+135, .55), (t+190, 1), (t+265, 0)])
    tongue = ('<path d="M0 8V16M-3 20L0 16 3 20" fill="none" '
              'stroke="#fa4777" stroke-width="2.3" stroke-linecap="round"/>')
    face += group(motion('flick', 'transform', [(t, f'scaleY({v})') for t,v in flick]), tongue)
    stars = ''.join(f'<path transform="translate({x} {y})" d="M0 -6L1.6 -1.6 6 0 1.6 1.6 0 6 -1.6 1.6 -6 0 -1.6 -1.6Z" fill="#ffda48" stroke="#ec9226" stroke-width=".8"/>'
                    for x,y in [(-20,-12),(19,-9)])
    face = group(motion('chomp','transform',pop),face) + expression('sparkle',joy,stars)
    art.append(group(travel,face))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="-24 -36 {width+48} 198" width="{width+48}" height="198">
<desc>Happy snake grows one segment per active contribution day.</desc>
<defs>
<linearGradient id="plum" x2="0" y2="1"><stop stop-color="#ce94ff"/><stop offset="1" stop-color="#853deb"/></linearGradient>
<linearGradient id="scales"><stop stop-color="#ae73ff"/><stop offset="1" stop-color="#7836ee"/></linearGradient>
</defs>
<style>{''.join(css)}</style>
{''.join(art)}
</svg>"""


if __name__ == '__main__':
    for filename in sys.argv[1:]:
        p=Path(filename)
        output=grow(p.read_text())
        ET.fromstring(output)
        p.write_text(output)

