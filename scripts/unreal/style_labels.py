"""Give the raw <text> labels on rendered pictures the site's label style.

Write a picture's labels as plain <text> (class="dim" for a second line, a
<rect fill="#04101c"> behind any that sit on a busy spot), then run
    py -3 scripts/unreal/style_labels.py
from the repo root. Groups that are already styled are skipped. LOOK holds what
the plain text cannot say: the color of the thing a label names, and the point
a pointer line should reach. CSS: ".on-render .tag" in style.css.
"""
import glob, html, json, re

WIDE = json.load(open('scripts/unreal/source-serif-widths.json', encoding='utf-8'))   # em widths of the label font, Source Serif 4 at 600

# picture: {start of label: (color, pointer target or None, flags)}; h = heading size, s = second-line style,
# t = not a second line, b = starts a new label, i = keep the lower-case start
B, G, V, P, O, R, W = 'blue', 'green', 'violet', 'pink', 'gold', 'red', ''
LOOK = {
 'schlenk-line-used-hood': {'inert': (G,), 'vacuum': (V,), 'stopcock': (W, (438, 146)), 'Drierite': (B,)},
 'cannula-transfer': {'inert': (G, (77, 66)), 'cannula': (W, (372, 74)), 'septum': (W,), 'gas out': (G,)},
 'fpt-freeze': {'open': (W, (98, 164)), 'to nitrogen': (G,)},
 'fpt-evacuate': {'open': (W, (98, 164)), 'to vacuum': (V,), 'gas pumped': (V,)},
 'fpt-isolate': {'shut': (W, (96, 108))}, 'fpt-thaw': {'shut': (W, (58, 118))},
 'living-anionic': {'1.': (B, None, 'h'), '2.': (G, None, 'h'), '3.': (O, None, 'h'), 'Living': (O,), 'Li': (V,)},
 'block-phases': {'17': (B,), '25': (B,), '34': (B,), '50': (B,), 'Sph': (W, None, 'h'), 'Cyl': (W, None, 'h'), 'Dou': (W, None, 'h'), 'Lam': (W, None, 'h')},
 'gyroid': {'one': (B, None, 'h'), 'both': (W, None, 'h'), 'its': (O, None, 'h')},
 'bottlebrush-architecture': {'linear': (W, None, 'h'), 'comb': (W, None, 'h'), 'coiled': (W, None, 's'), 'few': (W, None, 's')},
 'coil-overlap': {'dil': (W, None, 'h'), 'ove': (W, None, 'h'), 'sem': (W, None, 'h'), 'c ': (W, None, 's'), 'coils': (W, None, 's'), 'coil size': (O,)},
 'p3ht-packing': {'along': (O,), 'across': (G,), 'flat': (B, (524, 101)), 'hexyl': (W, (489, 166))},
 'copolymer-sequences': {'': (W, None, 'h')},
 'gel-swelling': {'Dry': (W, None, 'h'), 'Swo': (W, None, 'h'), 'solvent': (G,), 'goes in': (G, None, 'i'), 'network': (B,)},
 'rubber-elasticity': {'Rel': (W, None, 'h'), 'coiled': (W, None, 's'), 'many': (W, None, 's'), 'gold': (O,), 'same': (O, None, 's')},
 'polyisoprene-isomers': {'gold': (O,), '<tspan': (W, None, 'h')},
 'coil-globule-v2': {'below': (B,), 'above': (O,)},
 'dendrimer': {'G': (W, None, 'h'), **{k: (O,) for k in ('4 ', '8 ', '16', '32', '64')}},
 'reptation-v2': {'tube': (W, (352, 150)), 'empty': (W, (146, 236)), 'head': (O, (633, 205))},
 'electrospinning': {'high': (R,), 'polymer': (B,), 'bending': (B, (402, 233)), 'ground': (G,), 'Taylor': (O,), 'straight': (B,)},
 'gpc-column': {'small': (G,), 'medium': (O,), 'large': (P,), 'steel': (W, None, 's')},
 'gpc-bead': {'large': (P,), 'small': (G,)},
 'chain-coupling': {'chain A': (B,), 'chain B': (G,), 'coupling': (O,)},
 'light-scattering': {'small': (W, None, 'h'), 'big': (W, None, 'h'), 'faint': (G,), 'strong': (G,)},
 'atrp-equilibrium-v2': {'Dormant': (R, (246, 277)), 'Dormant chain, Br&#32;': (R, (466, 303)), 'Radical': (P, (306, 175)), 'Monomer': (B, (331, 101)), 'Br': (O, (470, 150)), 'Cu': (O, (399, 311))},
 'polyurethane-segments': {'Hard': (B,), 'Soft': (O,), 'HO': (R,), 'NCO': (V,)},
 'step-vs-chain': {'longest': (O, None, 't')},
 'emulsion-overview': {'radical': (P,), 'swollen': (G,), 'growing': (B,), 'monomer droplet': (G,)},
 'network-junctions': {'all': (G,), 'two': (O,), 'one': (O,)},
 'self-healing': {'1.': (O,), '2.': (O,), '3.': (O,)},
 'vitrimer': {'1.': (O,), '2.': (O,), '3.': (O,), 'old': (O,), 'new': (G,), 'free': (R,)},
 'nylon-sheet': {'H bond': (O,)},
 'gel-effect-v2': {'low': (W, None, 'h'), 'high': (W, None, 'h'), 'about': (P,)},
 'siloxane-chain': {'polyeth': (W, None, 'h'), 'poly(': (W, None, 'h'), 'this': (O,), 'oxygen': (W, None, 'b'), 'carbon': (W, None, 'b'), 'hydrogen': (W, None, 'b')},
 'free-volume': {'few': (O,), 'more': (O,)},
 'dsc-cell': {'heater': (O, (112, 180)), 'thermo': (G,)},
 'lamella': {'one': (O, (466, 354))},
 'lamella-stack': {'crystal': (B,), 'amorphous': (G,), 'tie': (O, (198, 142))},
 'spherulite-growth': {'': (O,)},
 'spherulite': {'nucleus': (O,), 'twisted': (B,)},
 'cold-drawing': {'gold': (O,), 'same': (O,), 'length': (O,)},
 'extruder': {'heater': (O,), 'strand': (O,), 'feed': (W, None, 'h'), 'comp': (W, None, 'h'), 'met': (W, None, 'h')},
 'tga-balance': {'tare': (W, (150, 92)), 'thermo': (G,), 'furnace': (O,), 'gas': (B,), 'sample in': (B,)},
 'dma-clamps': {'single': (W, None, 'h'), 'three': (W, None, 'h'), 'film': (W, None, 'h'), 'moves': (O,), 'soft': (W, None, 's'), 'stiff': (W, None, 's'), 'thin': (W, None, 's')},
 'tacticity': {'': (W, None, 'h')},
 'polymer-helices': {'poly': (W, None, 'h'), 'iso': (W, None, 'h'), 'PTFE': (W, None, 'h'), 'end': (W, None, 's')},
}
SIZE = {'h': 15.5, 't': 13.5, 's': 12}

def width(t, role):
    plain = html.unescape(re.sub(r'<[^>]+>', '', t))
    w = sum(WIDE.get(c, .62) for c in plain) * SIZE[role]
    return w

n1 = lambda v: ('%.1f' % v).rstrip('0').rstrip('.')
attr = lambda s, k, d='': (re.search(r'(?<![\w-])%s="([^"]*)"' % k, s) or [0, d])[1]

def style(name, W_, inner):
    look = LOOK.get(name, {})
    def find(t):
        ks = [k for k in look if t.startswith(k)]
        v = look[max(ks, key=len)] if ks else ('',)
        return v + ('', None, '')[len(v):]
    rects = [[float(attr(a, k)) for k in ('x', 'y', 'width', 'height')] for a in re.findall(r'<rect([^>]*#04101c[^>]*)/>', inner)]
    blocks, keep = [], []
    for a, t in re.findall(r'<text([^>]*)>(.*?)</text>', inner, re.S):
        if re.fullmatch(r'\d', t): keep.append('<text%s>%s</text>' % (a, t)); continue   # numbers drawn inside their own circles
        x, y, an = float(attr(a, 'x')), float(attr(a, 'y')), attr(a, 'text-anchor', 'start')
        look1 = find(t); role = look1[2] if look1[2] and look1[2] in 'st' else 's' if 'dim' in attr(a, 'class') else 'h' if look1[2] == 'h' else 't'
        p = blocks[-1] if blocks else None
        if p and p['x'] == x and p['an'] == an and 0 < y - p['l'][-1][0] <= 18 and look1[2] != 'b' and look1[0] in ('', p['c']): p['l'].append((y, t, role))
        else: blocks.append(dict(x=x, an=an, l=[(y, t, role)], c=look1[0], low=look1[2] == 'i', to=look1[1], pill=any(r[0] <= x <= r[0] + r[2] and r[1] <= y <= r[1] + r[3] for r in rects)))
    rest = re.sub(r'<text[^>]*>.*?</text>|<rect[^>]*#04101c[^>]*/>', '', inner, flags=re.S)
    if name == 'lamella-stack': rest = re.sub(r'<path[^>]*/>', '', rest)   # the pointer replaces it
    out = [l.strip() for l in rest.splitlines() if l.strip()] + keep
    for b in blocks:
        y0, t0, r0 = b['l'][0]; num = re.match(r'(\d)\. (.*)', t0, re.S)
        if num: t0 = num[2]
        if r0 != 's' and not b['low'] and re.match('[a-z]', t0) and not t0.startswith('r<'): t0 = t0[0].upper() + t0[1:]
        lines = [(y0, t0, r0)] + b['l'][1:]; pre = 24 if num else 0
        w = max(width(t, r) + (pre if i == 0 else 0) for i, (_, t, r) in enumerate(lines)); pad = 9 if b['pill'] else 0
        left = b['x'] - {'start': 0, 'middle': w / 2, 'end': w}[b['an']]
        dx = max(0, 6 + pad - left) - max(0, left + w + pad - (W_ - 6)); left += dx; x = b['x'] + dx
        top, bot = y0 - 14.5, lines[-1][0] + 6.5
        s = '<g class="%s">' % ('tag ' + b['c']).strip()
        if b['to']:
            tx, ty = b['to']; m = 0 if b['pill'] else 4
            sx, sy = min(max(tx, left - pad - m), left + w + pad + m), min(max(ty, top - m / 4), bot)
            if b['pill'] and sx in (left - pad, left + w + pad): sy = min(max(sy, top + 9), bot - 9)
            elif b['pill']: sx = min(max(sx, left), left + w)
            s += '<path class="lead" d="M%s,%s L%s,%s"/><circle class="dot" cx="%s" cy="%s" r="2.8"/>' % tuple(map(n1, (sx, sy, tx, ty, tx, ty)))
        if b['pill']: s += '<rect class="pill" x="%s" y="%s" width="%s" height="%s" rx="10.5"/>' % tuple(map(n1, (left - pad, top, w + 2 * pad, bot - top)))
        for i, (y, t, r) in enumerate(lines):
            lx = x
            if i == 0 and num:
                l1 = x - {'start': 0, 'middle': (width(t0, r0) + pre) / 2, 'end': width(t0, r0) + pre}[b['an']]
                s += '<circle class="num" cx="%s" cy="%s" r="8.5"/><text class="num" x="%s" y="%s" text-anchor="middle">%s</text>' % (n1(l1 + 8.5), n1(y - 4.5), n1(l1 + 8.5), n1(y - .5), num[1])
                lx += pre * {'start': 1, 'middle': .5, 'end': 0}[b['an']]
            cls = {'h': ' class="head"', 't': '', 's': ' class="sub"'}[r]; an = '' if b['an'] == 'start' else ' text-anchor="%s"' % b['an']
            s += '<text%s x="%s" y="%s"%s>%s</text>' % (cls, n1(lx), n1(y), an, t)
        out.append(s + '</g>')
    return out

if __name__ == '__main__':
    for f in glob.glob('*.html') + glob.glob('scripts/family-panels/*.html'):
        src = open(f, encoding='utf-8', newline='').read(); nl = '\r\n' if '\r\n' in src else '\n'
        def one(m):
            if 'class="tag' in m[3]: return m[0]
            ind = '\n' + ' ' * 10
            return m[1] + m[2] + ind + ind.join(style(re.search(r'figures/([\w-]+)', m[1])[1], float(attr(m[1], 'viewBox').split()[2]), m[3])) + '\n        </g>' + m[4]
        new = re.sub(r'(<svg class="diagram-svg"(?:(?!</svg>|on-render).)*?)(<g class="on-render"[^>]*>)(.*?)</g>(\s*</svg>)', one, src.replace('\r\n', '\n'), flags=re.S)
        if new.replace('\n', nl) != src: open(f, 'w', encoding='utf-8', newline='').write(new.replace('\n', nl)); print('styled', f)
