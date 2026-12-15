"""
One-time local prep. Run only when the fonts change; outputs are committed,
so the daily workflow needs nothing but the standard library.

  fonts -> fonts/*.woff2 (ASCII-only subsets, embedded into every card)
  needs fonts/JetBrainsMono.ttf + fonts/SchibstedGrotesk.ttf (variable TTFs from github.com/google/fonts, OFL)

    pip install fonttools brotli
    python scripts/prep_assets.py
"""
import os

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
FONTS = os.path.join(ROOT, "fonts")


def subset_font(src, dst, wght=None):
    font = TTFont(os.path.join(FONTS, src))
    if wght and "fvar" in font:
        font = instancer.instantiateVariableFont(font, {"wght": wght})
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["kern", "liga"]
    sub = subset.Subsetter(opts)
    sub.populate(text="".join(chr(c) for c in range(32, 127)) + "·—→←✓▸●★│─’")
    sub.subset(font)
    font.flavor = "woff2"
    font.save(os.path.join(FONTS, dst))
    print("wrote", dst, os.path.getsize(os.path.join(FONTS, dst)), "bytes")


if __name__ == "__main__":
    subset_font("SchibstedGrotesk.ttf", "sans.woff2", wght=500)
    subset_font("SchibstedGrotesk.ttf", "sans-bold.woff2", wght=800)
    subset_font("JetBrainsMono.ttf", "mono.woff2", wght=400)
    subset_font("JetBrainsMono.ttf", "mono-bold.woff2", wght=700)
