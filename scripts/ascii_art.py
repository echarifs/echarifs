"""Turn whatever profile picture is in avatar.png into an ASCII-art character grid.

Two steps:
  1. prep_square() -- grayscale, segment the subject from the backdrop, stretch
     tones inside the subject, crop a square around the head. Same approach as
     the original prep_photo_lite.py, kept here so the renderer has no other
     inputs.
  2. ramp_rows() -- sample the square into cols x rows luminance cells and map
     each cell onto a character ramp (bright -> space, dark -> dense glyph).
"""
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

RAMP = " .`:-=+*cs#%@"   # bright(sparse) -> dark(dense); leading space clears the backdrop
WHITE_FLOOR = 0.80      # luminance above this renders as blank
CONTRAST = 1.1
BRIGHTNESS = 1.0
GAMMA = 1.0


def prep_square(path, size=960, bg_distance=20, gamma=1.1, tone_cap=0.52):
    im = Image.open(path).convert("RGB").resize((size, size), Image.LANCZOS)
    rgb = np.asarray(im, dtype=np.float32)

    # backdrop colour estimated from the border ring
    border = np.concatenate(
        [rgb[:8].reshape(-1, 3), rgb[-8:].reshape(-1, 3),
         rgb[:, :8].reshape(-1, 3), rgb[:, -8:].reshape(-1, 3)]
    )
    bg = border.mean(axis=0)

    # subject = pixels far from the backdrop colour; close holes, drop speckle
    dist = np.linalg.norm(rgb - bg, axis=2)
    mask = (dist > bg_distance).astype(np.uint8) * 255
    m = Image.fromarray(mask, "L")
    close, opening = ImageFilter.MaxFilter(9), ImageFilter.MinFilter(9)
    mask = np.asarray(m.filter(close).filter(close).filter(opening).filter(opening)) > 128
    if not mask.any():  # plain background: treat the whole frame as subject
        mask = np.ones_like(mask, dtype=bool)

    # tone curve inside the subject: hair/clothes dense, skin mid-ramp,
    # backdrop forced to blank
    gray = rgb.mean(axis=2)
    lo, hi = np.percentile(gray[mask], [5, 78])
    tone = np.clip((gray - lo) / max(hi - lo, 1.0), 0.0, 1.0) ** (1.0 / gamma)
    tone = np.clip(tone * tone_cap, 0.0, tone_cap)
    prep = Image.fromarray((np.where(mask, tone, 1.0) * 255.0).astype(np.uint8), "L")

    # square crop around the head, biased to the upper mass
    ys, xs = np.where(mask)
    height = ys.max() - ys.min()
    side = int(height * 0.8) + 40
    head_cy = int(np.median(ys[ys < ys.min() + height * 0.45]))
    cx = int((xs.min() + xs.max()) // 2)
    canvas = Image.new("L", (side, side), 255)
    x0, y0 = cx - side // 2, max(head_cy - side // 2, 0)
    canvas.paste(prep, (-x0, -y0))
    return canvas


def ramp_rows(img, cols):
    rows = max(1, round(cols * 8 / 15))
    im = ImageEnhance.Brightness(img.convert("L")).enhance(BRIGHTNESS)
    im = ImageEnhance.Contrast(im).enhance(CONTRAST)
    im = im.resize((cols, rows), Image.LANCZOS)
    px = im.load()
    out = []
    for y in range(rows):
        chars = []
        for x in range(cols):
            lum = pow(px[x, y] / 255.0, GAMMA)
            if lum >= WHITE_FLOOR:
                chars.append(" ")
            else:
                idx = int((1.0 - lum) * (len(RAMP) - 1) + 0.5)
                chars.append(RAMP[max(0, min(len(RAMP) - 1, idx))])
        out.append("".join(chars))
    return out
