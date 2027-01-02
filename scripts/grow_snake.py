"""Convert Platane contribution SVGs into growing, collision-free snake loops."""
import os
import random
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
    # Both themes share the same random walk within a workflow run.
    rng = random.Random(os.getenv("GITHUB_RUN_ID"))
    route = [(x, -8) for x in xs[3::-1]]
    walk = random_walk(len(xs), len(ys), rng)
    points = [(xs[0] - 16*x, ys[0] + 16*y) for x,y in walk]
    # Cut across empty detours, without ever skipping a green square.
    index = {p: i for i,p in enumerate(points)}
    remaining = set(food)
    i = 0
    while i < len(points):
        x,y = points[i]
        route.append((x,y))
        remaining.discard((x,y))
        if not remaining and food:
            break
        next_i = i + 1
        for neighbor in [(x+16,y), (x-16,y), (x,y+16), (x,y-16)]:
            j = index.get(neighbor, -1)
            if j > next_i and not food.intersection(points[i+1:j]):
                next_i = j
        i = next_i
    return animate(route, cells, colors, food, width)


def random_walk(cols, rows, rng):
    """Merge 2x2 loops along a random spanning tree to avoid trapping the tail."""
    # Pad odd dimensions with a lane in the outside margin.
    blocks = [(x,y) for x in range(0,cols,2) for y in range(0,rows,2)]
    links = {}

    def connect(a,b):
        links.setdefault(a, set()).add(b)
        links.setdefault(b, set()).add(a)

    for x,y in blocks:
        loop = [(x,y), (x+1,y), (x+1,y+1), (x,y+1)]
        for a,b in zip(loop, loop[1:]+loop[:1]):
            connect(a,b)

    # Replace two facing edges with a pair of bridges between loops.
    unseen = set(blocks) - {(0,0)}
    stack = [(0,0)]
    while stack:
        x,y = stack[-1]
        options = [(dx,dy) for dx,dy in [(1,0),(-1,0),(0,1),(0,-1)]
                   if (x+2*dx,y+2*dy) in unseen]
        if not options:
            stack.pop()
            continue
        dx,dy = rng.choice(options)
        target = (x+2*dx,y+2*dy)
        stack.append(target)
        unseen.remove(target)
        a = (x+max(dx,0), y+max(dy,0))
        b = (a[0]+abs(dy), a[1]+abs(dx))
        c,d = (a[0]+dx,a[1]+dy), (b[0]+dx,b[1]+dy)
        for u,v in [(a,b),(c,d)]:
            links[u].remove(v)
            links[v].remove(u)
        connect(a,c)
        connect(b,d)

    path = [(0,0), rng.choice(sorted(links[0,0]))]
    while len(path) < len(links):
        path.append(next(iter(links[path[-1]] - {path[-2]})))
    return path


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
    sparkles = [(0, 0)]
    for k, ((x, y), t) in enumerate(bites.items(), 1):
        color = colors[cells[x, y]]
        shrink = motion(f'food{k}', 'transform', [(0,'scale(1)'), (t-130,'scale(1)'),
                                                 (t-85,'scale(1.18)'), (t,'scale(0)')])
        tile = f'<rect x="-6" y="-6" width="12" height="12" rx="3" fill="{color}"/>'
        art.append(f'<g transform="translate({x} {y})">{group(shrink, tile)}</g>')
        progress.append((t, f'scaleX({k/len(food):.6f})'))
        sparkles.extend([(t+15,0), (t+45,1), (t+165,1), (t+210,0)])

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

    face = """<rect x="-15" y="-13" width="30" height="26" rx="12" fill="url(#plum)" stroke="#54239b" stroke-width="1.5"/>
    <ellipse cy="6" rx="11" ry="6" fill="#ffddbe"/>
    <path d="M-10 -8Q-7 -11 -3 -10" fill="none" stroke="#ebd7ff" stroke-width="2" stroke-linecap="round"/>
    <g fill="#ff91bb"><ellipse cx="-10" cy="3" rx="3" ry="1.8"/><ellipse cx="10" cy="3" rx="3" ry="1.8"/></g>"""
    face += '<path d="M-10 -2Q-6 -9 -2 -2M2 -2Q6 -9 10 -2" fill="none" stroke="#281344" stroke-width="2.6" stroke-linecap="round"/>'
    face += '<path d="M-5 4Q0 11 5 4" fill="none" stroke="#351446" stroke-width="2" stroke-linecap="round"/>'
    stars = ''.join(f'<path transform="translate({x} {y})" d="M0 -6L1.6 -1.6 6 0 1.6 1.6 0 6 -1.6 1.6 -6 0 -1.6 -1.6Z" fill="#ffda48" stroke="#ec9226" stroke-width=".8"/>'
                    for x,y in [(-20,-12),(19,-9)])
    face += group(motion('sparkle','opacity',sparkles), stars)
    art.append(group(travel,face))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="-36 -36 {width+72} 198" width="{width+72}" height="198">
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

