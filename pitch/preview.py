#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Approximate visual preview of the generated .pptx (LibreOffice headless is
unavailable in this sandbox). Renders each slide's shapes/pictures/text with
Pillow into pitch/_preview/slide_NN.png plus a contact sheet. Emoji glyphs are
not rendered by DejaVu and will appear blank — they are decorative only."""
import os
from pptx import Presentation
from pptx.util import Emu
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml.ns import qn
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
PPTX = os.path.join(HERE, "Pocket_HIDS_Pitch.pptx")
OUT = os.path.join(HERE, "_preview")
os.makedirs(OUT, exist_ok=True)

PXI = 110  # px per inch
EMU_IN = 914400
def px(emu): return int(round(emu / EMU_IN * PXI))

FONT_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
_fc = {}
def font(size, bold):
    key = (size, bold)
    if key not in _fc:
        _fc[key] = ImageFont.truetype(FONT_B if bold else FONT_R, max(8, int(size * PXI / 72)))
    return _fc[key]

def fill_rgba(shape):
    """Return (r,g,b,a) for a shape's solid fill, or None."""
    try:
        xPr = shape.fill._xPr
        solid = xPr.find(qn("a:solidFill"))
        if solid is None:
            return None
        srgb = solid.find(qn("a:srgbClr"))
        if srgb is None:
            return None
        rgb = srgb.get("val")
        r, g, b = int(rgb[0:2], 16), int(rgb[2:4], 16), int(rgb[4:6], 16)
        a = 255
        al = srgb.find(qn("a:alpha"))
        if al is not None:
            a = int(int(al.get("val")) / 100000 * 255)
        return (r, g, b, a)
    except Exception:
        return None

def slide_bg(slide):
    try:
        srgb = slide.background.fill._xPr.find(qn("a:solidFill")).find(qn("a:srgbClr"))
        v = srgb.get("val")
        return (int(v[0:2],16), int(v[2:4],16), int(v[4:6],16))
    except Exception:
        return (245, 243, 239)

def wrap(draw, text, fnt, maxw):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=fnt) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines

def render_slide(slide, idx):
    W = px(prs.slide_width); H = px(prs.slide_height)
    img = Image.new("RGB", (W, H), slide_bg(slide))
    for sh in slide.shapes:
        l, t = px(sh.left or 0), px(sh.top or 0)
        w, h = px(sh.width or 0), px(sh.height or 0)
        # pictures
        if sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
            try:
                import io
                pic = Image.open(io.BytesIO(sh.image.blob)).convert("RGB")
                pic = pic.resize((max(1, w), max(1, h)))
                img.paste(pic, (l, t))
            except Exception:
                pass
            continue
        # filled shapes (rect / rounded rect)
        rgba = fill_rgba(sh)
        if rgba:
            overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            od = ImageDraw.Draw(overlay)
            radius = 16 if "ROUND" in str(getattr(sh, "auto_shape_type", "")) else 0
            try:
                od.rounded_rectangle([l, t, l + w, t + h], radius=radius, fill=rgba)
            except Exception:
                od.rectangle([l, t, l + w, t + h], fill=rgba)
            img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        # text
        if sh.has_text_frame and sh.text_frame.text.strip():
            draw = ImageDraw.Draw(img)
            cy = t + 6
            for para in sh.text_frame.paragraphs:
                if not para.runs:
                    continue
                txt = "".join(r.text for r in para.runs)
                r0 = para.runs[0]
                sz = r0.font.size.pt if r0.font.size else 14
                bold = bool(r0.font.bold)
                col = (31, 41, 55)
                if r0.font.color and r0.font.color.type is not None:
                    try:
                        rgb = r0.font.color.rgb
                        col = (rgb[0], rgb[1], rgb[2])
                    except Exception:
                        pass
                fnt = font(sz, bold)
                align = str(para.alignment)
                for line in wrap(draw, txt, fnt, max(20, w - 8)):
                    lw = draw.textlength(line, font=fnt)
                    if "CENTER" in align:
                        lx = l + (w - lw) / 2
                    elif "RIGHT" in align:
                        lx = l + w - lw
                    else:
                        lx = l + 4
                    draw.text((lx, cy), line, font=fnt, fill=col)
                    cy += fnt.size * 1.18
                cy += 3
    out = os.path.join(OUT, f"slide_{idx:02d}.png")
    img.save(out)
    return img

prs = Presentation(PPTX)
imgs = []
for i, s in enumerate(prs.slides, 1):
    imgs.append(render_slide(s, i))
print("Rendered", len(imgs), "slides ->", OUT)

# contact sheet (2 cols x 5 rows)
cols, rows = 2, 5
pad = 18
cw, ch = imgs[0].size
sheet = Image.new("RGB", (cols*cw + pad*(cols+1), rows*ch + pad*(rows+1)), (228, 226, 220))
for i, im in enumerate(imgs):
    r, c = divmod(i, cols)
    sheet.paste(im, (pad + c*(cw+pad), pad + r*(ch+pad)))
sheet.save(os.path.join(OUT, "contact_sheet.png"))
print("Wrote contact_sheet.png", sheet.size)
