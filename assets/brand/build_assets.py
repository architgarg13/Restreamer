"""Regenerate every derived brand asset from the source lockup.

    python3 assets/brand/build_assets.py

Source of truth is ``assets/brand/restreamer-lockup.png`` (the full composition:
icon tile + wordmark + tagline + "by samajh.ai"). Everything else is derived:

    assets/brand/logo-<size>.png   icon mark, for docs / future web use
    agent/restreamer.ico           Windows icon for the exe + installer
    agent/brand.py                 base64 data URIs inlined into the served pages

The pages must work offline on a client box with no CDN and no static-file route,
so the mark ships inside the HTML string as a data URI rather than as a file.

The lockup is a soft-glow render with no crisp tile edge, so we crop the glyph and
composite it onto a sharp rounded tile in the app's own surface colour instead of
trying to key out its background.
"""

import base64
import os
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
SRC = os.path.join(HERE, 'restreamer-lockup.png')

# Bounds of the camera -> arrows -> cloud band, measured in the source. Deliberately
# tighter than the full ring: at 26-32px the ring's dashed arcs turn the mark to mush,
# so we crop to the band and let only a hint of the ring survive at the edges.
GLYPH = (496, 222, 1042, 423)
PAD = 1.06                    # square side as a multiple of the band's long edge
SURFACE = (13, 18, 28, 255)   # --surface-1, so the tile sits flush with the UI
RADIUS = 0.22                 # squircle-ish corner, as a fraction of the side
SIZES = (512, 256, 128, 96, 64, 48, 32)
ICO_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def build_tile() -> Image.Image:
    src = Image.open(SRC).convert('RGB')
    x0, y0, x1, y1 = GLYPH
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    half = int(max(x1 - x0, y1 - y0) * PAD) // 2
    glyph = src.crop((cx - half, cy - half, cx + half, cy + half)) \
               .resize((1024, 1024), Image.LANCZOS)

    ss = 4                    # supersample the mask so the corners stay smooth
    m = Image.new('L', (1024 * ss, 1024 * ss), 0)
    ImageDraw.Draw(m).rounded_rectangle(
        [0, 0, 1024 * ss - 1, 1024 * ss - 1], radius=int(1024 * ss * RADIUS), fill=255)

    tile = Image.new('RGBA', (1024, 1024), SURFACE)
    tile.paste(glyph, (0, 0))
    tile.putalpha(m.resize((1024, 1024), Image.LANCZOS))
    return tile


def data_uri(tile: Image.Image, size: int, colors: int = 128) -> str:
    """A quantised PNG data URI — these render at 26-32px, so 128 colours is plenty."""
    tmp = os.path.join(HERE, f'.tmp-{size}.png')
    tile.resize((size, size), Image.LANCZOS) \
        .quantize(colors=colors, method=Image.FASTOCTREE) \
        .save(tmp, optimize=True)
    with open(tmp, 'rb') as f:
        b64 = base64.b64encode(f.read()).decode('ascii')
    os.remove(tmp)
    return 'data:image/png;base64,' + b64


def main():
    tile = build_tile()

    for s in SIZES:
        tile.resize((s, s), Image.LANCZOS).save(os.path.join(HERE, f'logo-{s}.png'), optimize=True)

    tile.resize((256, 256), Image.LANCZOS).save(
        os.path.join(ROOT, 'agent', 'restreamer.ico'), sizes=ICO_SIZES)

    mark = data_uri(tile, 64)
    icon = data_uri(tile, 32)
    with open(os.path.join(ROOT, 'agent', 'brand.py'), 'w', encoding='utf-8') as f:
        f.write('"""Brand assets inlined as data URIs — GENERATED, do not edit by hand.\n\n'
                'Regenerate with:  python3 assets/brand/build_assets.py\n'
                'Source: assets/brand/restreamer-lockup.png\n\n'
                'Inlined rather than served as files because the wizard and dashboard are\n'
                'self-contained HTML strings that must work offline on a client box.\n"""\n\n')
        f.write(f'LOGO_MARK = "{mark}"\n\n')
        f.write(f'FAVICON = "{icon}"\n')

    print(f'logo-*.png, agent/restreamer.ico, agent/brand.py '
          f'(mark {len(mark)//1024}KB, favicon {len(icon)//1024}KB)')


if __name__ == '__main__':
    main()
