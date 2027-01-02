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
            pos = (int(e.get('x')), int(e.get('y')))
            cells[pos] = levels[classes[1]] if len(classes)>1 else 'ce'
    if not cells:
        raise ValueError('No contribution cells found')
    xs = sorted({x for x,y in cells})
    ys = sorted({y for x,y in cells})
    path = [(x,y) for i,x in enumerate(xs) for y in (ys if i%2==0 else ys[::-1])]
    assert set(path) == set(cells)
    # Enter from above the first column with a three-segment body.
    route = [(xs[0],ys[0]-32),(xs[0],ys[0]-16)] + path
    length = 3
    tail = 0
    exits = {}
    foods = {}
    for i,p in enumerate(route):
        if cells.get(p,'ce') != 'ce':
            length += 1
            foods[p] = i
        new_tail = max(0,i-length+1)
        while tail < new_tail:
            exits[tail] = i
            tail += 1
    total = len(route)+12
    duration = total*120
    def pct(i):
        return f'{100*i/total:.6f}%'
    css = []
    shapes = []
    def anim(name, frames):
        css.append(f'@keyframes {name}{{{frames}}}')
        return f'animation:{name} {duration}ms steps(1,end) infinite'
    for j,(x,y) in enumerate(path):
        p=(x,y)
        color=colors[cells[p]]
        extra=''
        if p in foods:
            t=pct(foods[p])
            extra=f' style="{anim("food"+str(j),f"0%{{fill:{color}}}{t},100%{{fill:{colors[chr(99)+chr(101)]}}}")}"'
        shapes.append(f'<rect x="{x}" y="{y}" width="12" height="12" rx="2" fill="{color}"{extra}/>')
    for i,(x,y) in enumerate(route):
        start=pct(i)
        end=pct(exits[i]) if i in exits else '100%'
        frames=(f'0%{{opacity:0}}' if i else '')+f'{start}{{opacity:1}}'
        if i in exits:
            frames+=f'{end},100%{{opacity:0}}'
        else:
            frames+='100%{opacity:1}'
        a=anim('body'+str(i),frames)
        shapes.append(f'<rect x="{x}" y="{y}" width="12" height="12" rx="4" fill="{colors.get("cs","purple")}" opacity="{1 if i==0 else 0}" style="{a}"/>')
    # The original calendar palette is retained; the bar shows eaten days.
    n=len(foods)
    if n:
        frames='0%{width:0px}'+''.join(f'{pct(i)}{{width:{(xs[-1]-xs[0]+12)*k/n:.3f}px}}' for k,i in enumerate(sorted(foods.values()),1))
        a=anim('progress',frames)
        shapes.append(f'<rect x="{xs[0]}" y="144" width="0" height="12" rx="2" fill="{colors["c3"]}" style="{a}"/>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{root.get("viewBox")}" width="{root.get("width")}" height="{root.get("height")}"><desc>Growing contribution snake: one extra segment per active day.</desc><style>{"".join(css)}</style>{"".join(shapes)}</svg>'

if __name__ == '__main__':
    for filename in sys.argv[1:]:
        p=Path(filename)
        output=grow(p.read_text())
        ET.fromstring(output)
        p.write_text(output)
