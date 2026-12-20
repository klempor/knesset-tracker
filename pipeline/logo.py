"""The logo of מפקח הנבחרים: the Knesset building (a long flat roof over a row of tall square
columns, on a stepped base) under a magnifying glass. Under the lens the building is enlarged
and lit; outside it stays muted."""
import sys

LX, LY, LR, MAG = 27.5, 29, 12.6, 1.4


def building(col, roof, base, sw=1.0):
    g = []
    g.append(f'<rect x="8.5" y="20.5" width="47" height="3.6" rx=".6" fill="{roof}"/>')  # the roof slab
    g.append(f'<rect x="10" y="24" width="44" height="1.1" fill="{roof}" opacity=".55"/>')  # its shadow line
    n, x0, x1 = 10, 11.2, 51.6
    step = (x1 - x0) / (n - 1)
    for i in range(n):  # the columns
        x = x0 + i * step
        g.append(f'<rect x="{x - 1.05:.2f}" y="25" width="2.1" height="16.6" fill="{col}"/>')
    g.append(f'<rect x="9.5" y="41.4" width="45" height="2.4" fill="{base}"/>')  # the base and steps
    g.append(f'<rect x="7.5" y="43.8" width="49" height="1.8" fill="{base}" opacity=".8"/>')
    g.append(f'<rect x="5.5" y="45.6" width="53" height="1.6" fill="{base}" opacity=".6"/>')
    return ''.join(g)


hx1, hy1 = LX + LR * .72, LY + LR * .72
hx2, hy2 = hx1 + 12.5, hy1 + 12.5
svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
       f'<defs><clipPath id="mc"><circle cx="{LX}" cy="{LY}" r="{LR - 1.2}"/></clipPath>'
       '<radialGradient id="ml" cx=".4" cy=".35" r=".8"><stop offset="0" stop-color="#2d5884"/><stop offset="1" stop-color="#16304e"/></radialGradient></defs>'
       '<rect width="64" height="64" rx="16" fill="#0f2238"/>'
       + building('#5f7ea3', '#7d97b8', '#4d6a8f')
       + f'<circle cx="{LX}" cy="{LY}" r="{LR}" fill="url(#ml)"/>'
       + f'<g clip-path="url(#mc)"><g transform="translate({LX} {LY}) scale({MAG}) translate({-LX} {-LY})">'
       + building('#f3dca4', '#fff1cc', '#e9cf94') + '</g></g>'
       + f'<path d="M{hx1:.1f} {hy1:.1f}L{hx2:.1f} {hy2:.1f}" stroke="#c9a45c" stroke-width="5.4" stroke-linecap="round"/>'
       + f'<circle cx="{LX}" cy="{LY}" r="{LR}" fill="none" stroke="#e9cf94" stroke-width="2.8"/>'
       + f'<path d="M{LX - 8:.1f} {LY - 5:.1f}A9.5 9.5 0 0 1 {LX - 1.5:.1f} {LY - 9.6:.1f}" fill="none" stroke="#fff" stroke-opacity=".4" stroke-width="1.5" stroke-linecap="round"/>'
       + '</svg>')
open(sys.argv[1], 'w').write(svg)
print(svg)
