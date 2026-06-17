#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Build a 10-slide editable pitch deck (Pocket_HIDS_Pitch.pptx) for the Reitoria.

Re-runnable: transcodes the .webp 3D renders to .png (PowerPoint cannot embed
.webp reliably), then assembles a clean, brand-aligned deck with python-pptx.

The narrative is anchored on the Quintupla Helice (Quintuple Helix) theory and
the dimensions of Sustainability, condensing the 18-slide interactive web deck
(../index.html) into a 10-slide idea pitch in pt-BR.

Run:  python3 pitch/build_pptx.py   (from repo root)
"""

import os
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn
from PIL import Image

# ----------------------------------------------------------------------------
# Paths
# ----------------------------------------------------------------------------
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
RENDERS = os.path.join(ROOT, "Pocket_HIDS_Images_3D_Renders")
PITCH_DIR = os.path.join(ROOT, "pitch")
IMG_DIR = os.path.join(PITCH_DIR, "_img")
OUT = os.path.join(PITCH_DIR, "Pocket_HIDS_Pitch.pptx")
os.makedirs(IMG_DIR, exist_ok=True)

# ----------------------------------------------------------------------------
# Design tokens (mirrored from style.css)
# ----------------------------------------------------------------------------
PRIMARY   = RGBColor(0x04, 0x78, 0x57)   # emerald
SECONDARY = RGBColor(0x06, 0x5f, 0x46)   # deep forest
ACCENT    = RGBColor(0xc2, 0x41, 0x0c)   # terracotta
BG        = RGBColor(0xf5, 0xf3, 0xef)   # warm sand
CARD_BG   = RGBColor(0xff, 0xff, 0xff)
TEXT_1    = RGBColor(0x1f, 0x29, 0x37)   # charcoal
TEXT_2    = RGBColor(0x4b, 0x55, 0x63)   # slate
WHITE     = RGBColor(0xff, 0xff, 0xff)
LIGHT_TINT = RGBColor(0xec, 0xf3, 0xf0)  # subtle emerald tint for cards

HEAD_FONT = "Outfit"
BODY_FONT = "Inter"

# 16:9 widescreen
SW = Inches(13.333)
SH = Inches(7.5)

# ----------------------------------------------------------------------------
# Image helper: transcode .webp -> .png
# ----------------------------------------------------------------------------
MAX_DIM = 1920  # cap longest side so the deck stays light enough to email

def png_from(src_path, name):
    """Transcode/downscale an image to a presentation-friendly JPEG under
    pitch/_img/ and return its path. The .webp 3D renders are converted (PowerPoint
    cannot embed .webp reliably); oversized images are downscaled."""
    if not os.path.exists(src_path):
        raise FileNotFoundError(src_path)
    out = os.path.join(IMG_DIR, name + ".jpg")
    with Image.open(src_path) as im:
        im = im.convert("RGB")
        if max(im.size) > MAX_DIM:
            im.thumbnail((MAX_DIM, MAX_DIM), Image.LANCZOS)
        im.save(out, "JPEG", quality=85, optimize=True)
    return out

def imsize(path):
    with Image.open(path) as im:
        return im.size  # (w, h)

# ----------------------------------------------------------------------------
# Low-level drawing helpers
# ----------------------------------------------------------------------------
def blank_slide(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])  # truly blank

def solid_bg(slide, color):
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = color

def set_alpha(shape, opacity):
    """opacity 0..1 -> add <a:alpha> to the shape's solid fill."""
    try:
        xPr = shape.fill._xPr
        solid = xPr.find(qn("a:solidFill"))
        srgb = solid.find(qn("a:srgbClr"))
        alpha = srgb.find(qn("a:alpha"))
        if alpha is None:
            alpha = srgb.makeelement(qn("a:alpha"), {})
            srgb.append(alpha)
        alpha.set("val", str(int(opacity * 100000)))
    except Exception:
        pass

def no_line(shape):
    shape.line.fill.background()

def cover_image(slide, path, left=0, top=0, width=None, height=None):
    """Place image scaled to COVER the target box (centered, may overflow)."""
    width = width or SW
    height = height or SH
    iw, ih = imsize(path)
    scale = max(width / iw, height / ih)
    w = int(iw * scale)
    h = int(ih * scale)
    l = int(left + (width - w) / 2)
    t = int(top + (height - h) / 2)
    return slide.shapes.add_picture(path, l, t, w, h)

def contain_image(slide, path, left, top, width, height):
    """Place image scaled to FIT inside the box (centered, no crop)."""
    iw, ih = imsize(path)
    scale = min(width / iw, height / ih)
    w = int(iw * scale)
    h = int(ih * scale)
    l = int(left + (width - w) / 2)
    t = int(top + (height - h) / 2)
    return slide.shapes.add_picture(path, l, t, w, h)

def rect(slide, left, top, width, height, color, opacity=None, shape=MSO_SHAPE.RECTANGLE):
    sp = slide.shapes.add_shape(shape, left, top, width, height)
    sp.fill.solid()
    sp.fill.fore_color.rgb = color
    no_line(sp)
    sp.shadow.inherit = False
    if opacity is not None:
        set_alpha(sp, opacity)
    return sp

def textbox(slide, left, top, width, height, anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    return tb, tf

def style_run(run, text, size, color, bold=False, font=BODY_FONT, italic=False):
    run.text = text
    run.font.size = Pt(size)
    run.font.color.rgb = color
    run.font.bold = bold
    run.font.italic = italic
    run.font.name = font

def add_para(tf, text, size, color, bold=False, font=BODY_FONT, align=PP_ALIGN.LEFT,
             space_after=4, space_before=0, line_spacing=1.05, first=False):
    p = tf.paragraphs[0] if first and not tf.paragraphs[0].runs else tf.add_paragraph()
    p.alignment = align
    p.space_after = Pt(space_after)
    p.space_before = Pt(space_before)
    p.line_spacing = line_spacing
    r = p.add_run()
    style_run(r, text, size, color, bold=bold, font=font)
    return p

# ----------------------------------------------------------------------------
# Composite helpers
# ----------------------------------------------------------------------------
MARGIN = Inches(0.7)

def section_header(slide, title, subtitle=None, on_dark=False):
    """Standard top title + subtitle for content slides + accent bar."""
    tcol = WHITE if on_dark else TEXT_1
    scol = RGBColor(0xe5, 0xe7, 0xeb) if on_dark else TEXT_2
    # accent bar
    rect(slide, MARGIN, Inches(0.62), Inches(0.55), Inches(0.09), ACCENT)
    _, tf = textbox(slide, MARGIN, Inches(0.72), SW - 2 * MARGIN, Inches(1.2))
    add_para(tf, title, 30, tcol, bold=True, font=HEAD_FONT, first=True, space_after=2)
    if subtitle:
        add_para(tf, subtitle, 14.5, scol, font=BODY_FONT, line_spacing=1.05)

def card(slide, left, top, width, height, accent, icon=None, title=None,
         body=None, bullets=None, tag=None, title_size=15, body_size=11):
    """Rounded-rectangle card with a colored accent strip and content."""
    c = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
    c.fill.solid()
    c.fill.fore_color.rgb = CARD_BG
    c.line.color.rgb = RGBColor(0xe2, 0xe0, 0xda)
    c.line.width = Pt(0.75)
    c.shadow.inherit = False
    try:
        c.adjustments[0] = 0.06
    except Exception:
        pass
    # accent strip on top-left
    rect(slide, left, top, Inches(0.12), height, accent, shape=MSO_SHAPE.ROUNDED_RECTANGLE)

    pad = Inches(0.28)
    _, tf = textbox(slide, left + pad, top + Inches(0.2),
                    width - pad - Inches(0.18), height - Inches(0.35))
    first = True
    if tag:
        add_para(tf, tag.upper(), 9.5, accent, bold=True, font=HEAD_FONT, first=True, space_after=3)
        first = False
    if icon and title:
        p = tf.paragraphs[0] if first and not tf.paragraphs[0].runs else tf.add_paragraph()
        p.space_after = Pt(4)
        p.line_spacing = 1.0
        style_run(p.add_run(), icon + "  ", title_size + 3, TEXT_1)
        style_run(p.add_run(), title, title_size, SECONDARY, bold=True, font=HEAD_FONT)
        first = False
    elif title:
        add_para(tf, title, title_size, SECONDARY, bold=True, font=HEAD_FONT,
                 first=first, space_after=4)
        first = False
    if body:
        add_para(tf, body, body_size, TEXT_2, line_spacing=1.08, space_after=2)
    if bullets:
        for b in bullets:
            p = tf.add_paragraph()
            p.space_after = Pt(2)
            p.line_spacing = 1.05
            style_run(p.add_run(), "•  ", body_size, accent, bold=True)
            style_run(p.add_run(), b, body_size, TEXT_2)
    return c

def grid_positions(n_cols, n_rows, top, bottom_margin=Inches(0.5),
                   gap=Inches(0.28), left=MARGIN, right=MARGIN):
    """Return (left, top, w, h) tuples for a uniform grid."""
    area_w = SW - left - right
    cell_w = int((area_w - gap * (n_cols - 1)) / n_cols)
    area_h = SH - top - bottom_margin
    cell_h = int((area_h - gap * (n_rows - 1)) / n_rows)
    out = []
    for r in range(n_rows):
        for cidx in range(n_cols):
            l = int(left + cidx * (cell_w + gap))
            t = int(top + r * (cell_h + gap))
            out.append((l, t, cell_w, cell_h))
    return out

def footer_logos(slide):
    """Bottom-right logo bar on a white rounded panel so the logos read cleanly
    on any background (UNICAMP/DExS are dark-ink PNGs; HIDS is a white-bg JPG)."""
    logo_h = Inches(0.5)
    gap = Inches(0.3)
    specs = []  # (path, w, h)
    total_w = 0
    for fname in ("logo-unicamp.png", "logo-dexs.png", "logo-hids.jpg"):
        p = os.path.join(ASSETS, fname)
        if not os.path.exists(p):
            continue
        iw, ih = imsize(p)
        w = int(logo_h * iw / ih)
        specs.append((p, w, int(logo_h)))
        total_w += w
    if not specs:
        return
    total_w += int(gap) * (len(specs) - 1)
    pad = Inches(0.22)
    panel_w = total_w + 2 * int(pad)
    panel_h = int(logo_h) + 2 * int(Inches(0.16))
    panel_l = int(SW - MARGIN - panel_w)
    panel_t = int(SH - Inches(0.42) - panel_h)
    panel = rect(slide, panel_l, panel_t, panel_w, panel_h, WHITE, opacity=0.92,
                 shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    x = panel_l + int(pad)
    y = panel_t + int(Inches(0.16))
    for p, w, h in specs:
        slide.shapes.add_picture(p, int(x), int(y), w, h)
        x += w + int(gap)

# ============================================================================
# Build
# ============================================================================
def build():
    prs = Presentation()
    prs.slide_width = SW
    prs.slide_height = SH

    # Pre-transcode renders we will use
    hero = png_from(os.path.join(RENDERS, "enchanced_previas_post_production.webp"), "hero")
    depois = png_from(os.path.join(RENDERS, "previas_Pocket_HIDS2Scene 1.webp"), "depois")
    cta_bg = png_from(os.path.join(RENDERS, "enchanced_previas_post_production3.webp"), "cta")
    vis_a = png_from(os.path.join(RENDERS, "previas_Pocket_HIDSScene 10.webp"), "vis_a")
    vis_b = png_from(os.path.join(RENDERS, "previas_Pocket_HIDS2Scene 2.webp"), "vis_b")
    vis_c = png_from(os.path.join(RENDERS, "enchanced_previas_post_production2.webp"), "vis_c")
    lawn = png_from(os.path.join(ASSETS, "lawn-before.jpg"), "lawn")
    ideia_bg = png_from(os.path.join(RENDERS, "previas_Pocket_HIDSScene 16.webp"), "ideia")

    # ---- Slide 1: CAPA ------------------------------------------------------
    s = blank_slide(prs)
    cover_image(s, hero)
    rect(s, 0, 0, SW, SH, RGBColor(0x06, 0x1a, 0x14), opacity=0.55)
    rect(s, 0, 0, Inches(6.0), SH, RGBColor(0x00, 0x00, 0x00), opacity=0.28)
    _, tf = textbox(s, MARGIN, Inches(2.0), Inches(9.6), Inches(3.4))
    add_para(tf, "LABORATÓRIO VIVO DE SUSTENTABILIDADE", 14, RGBColor(0x9d, 0xe6, 0xc9),
             bold=True, font=HEAD_FONT, first=True, space_after=10)
    add_para(tf, "Pocket HIDS", 60, WHITE, bold=True, font=HEAD_FONT, space_after=2, line_spacing=0.98)
    add_para(tf, "Um portal de governança, inovação e natureza no coração da Unicamp.",
             20, RGBColor(0xf0, 0xf0, 0xf0), font=BODY_FONT, space_before=8, line_spacing=1.1)
    add_para(tf, "DExS  ·  UNICAMP  ·  2026", 13, RGBColor(0xcb, 0xd5, 0xd0),
             bold=True, font=HEAD_FONT, space_before=22)
    footer_logos(s)

    # ---- Slide 2: O DESAFIO & A OPORTUNIDADE -------------------------------
    s = blank_slide(prs)
    solid_bg(s, BG)
    section_header(s, "O Desafio & a Oportunidade",
                   "O antigo Banco do Brasil se torna o novo CONSU — e o entorno, uma oportunidade.")
    col_w = Inches(5.75)
    col_h = Inches(4.55)
    top = Inches(2.15)
    gap = Inches(0.45)
    left2 = int((SW - 2 * col_w - gap) / 2)
    # Hoje
    img_h = Inches(2.7)
    contain_image(s, lawn, left2, int(top), col_w, img_h)
    fr1 = rect(s, left2, int(top), col_w, img_h, RGBColor(0,0,0), opacity=0.0)  # frame placeholder (no fill)
    fr1.fill.background()
    fr1.line.color.rgb = RGBColor(0xd8, 0xd5, 0xce); fr1.line.width = Pt(1)
    rect(s, left2, int(top), Inches(1.3), Inches(0.42), TEXT_2)
    _, tg = textbox(s, left2 + Inches(0.12), int(top) + Inches(0.06), Inches(1.2), Inches(0.32), MSO_ANCHOR.MIDDLE)
    add_para(tg, "HOJE", 12, WHITE, bold=True, font=HEAD_FONT, first=True)
    _, t1 = textbox(s, left2, int(top) + img_h + Inches(0.18), col_w, Inches(1.5))
    add_para(t1, "3.800 m² de gramado subutilizado", 17, TEXT_1, bold=True, font=HEAD_FONT, first=True, space_after=4)
    add_para(t1, "Uma vasta área verde ociosa, sem uso definido, ao lado da futura sede da governança máxima da Unicamp.",
             12.5, TEXT_2, line_spacing=1.1)
    # Pocket HIDS
    right2 = left2 + col_w + gap
    contain_image(s, depois, right2, int(top), col_w, img_h)
    fr2 = rect(s, right2, int(top), col_w, img_h, RGBColor(0,0,0))
    fr2.fill.background()
    fr2.line.color.rgb = PRIMARY; fr2.line.width = Pt(1.5)
    rect(s, right2, int(top), Inches(1.9), Inches(0.42), PRIMARY)
    _, tg2 = textbox(s, right2 + Inches(0.12), int(top) + Inches(0.06), Inches(1.8), Inches(0.32), MSO_ANCHOR.MIDDLE)
    add_para(tg2, "POCKET HIDS", 12, WHITE, bold=True, font=HEAD_FONT, first=True)
    _, t2 = textbox(s, right2, int(top) + img_h + Inches(0.18), col_w, Inches(1.5))
    add_para(t2, "Uma praça científica viva", 17, PRIMARY, bold=True, font=HEAD_FONT, first=True, space_after=4)
    add_para(t2, "Um laboratório vivo de sustentabilidade na porta do CONSU, conectando pesquisa, natureza e inovação.",
             12.5, TEXT_2, line_spacing=1.1)
    # arrow
    ar = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, int(left2 + col_w + Inches(0.02)),
                            int(top + img_h/2 - Inches(0.28)), int(gap - Inches(0.04)), Inches(0.56))
    ar.fill.solid(); ar.fill.fore_color.rgb = ACCENT; no_line(ar); ar.shadow.inherit = False

    # ---- Slide 3: A IDEIA ---------------------------------------------------
    s = blank_slide(prs)
    cover_image(s, ideia_bg)
    rect(s, 0, 0, SW, SH, RGBColor(0x0a, 0x1f, 0x18), opacity=0.5)
    rect(s, 0, 0, Inches(7.6), SH, RGBColor(0x04, 0x16, 0x10), opacity=0.55)
    rect(s, MARGIN, Inches(1.0), Inches(0.55), Inches(0.09), ACCENT)
    _, tf = textbox(s, MARGIN, Inches(1.15), Inches(7.3), Inches(5.2))
    add_para(tf, "A Ideia", 34, WHITE, bold=True, font=HEAD_FONT, first=True, space_after=10)
    add_para(tf, "O Pocket HIDS transforma 3.800 m² ociosos em uma praça-laboratório viva "
                 "que une pesquisa, natureza e inovação.", 20, WHITE, font=BODY_FONT, line_spacing=1.18, space_after=10)
    add_para(tf, "É o protótipo físico, em micro-escala, do futuro distrito de inovação "
                 "e sustentabilidade da Unicamp — o HIDS. Cada elemento da praça devolve "
                 "algo ao ambiente e gera dados abertos para a ciência.",
             15, RGBColor(0xe5, 0xee, 0xea), font=BODY_FONT, line_spacing=1.25)
    # stat chips
    stats = [("3.800 m²", "Intervenção"), ("3", "Zonas"), ("6", "Pavilhões temáticos"), ("24", "Meses")]
    cw = Inches(2.7); ch = Inches(1.05); gp = Inches(0.22)
    x0 = MARGIN
    y0 = Inches(5.85)
    for i, (num, cap) in enumerate(stats):
        x = int(x0 + i * (cw + gp))
        ch_sp = rect(s, x, int(y0), cw, ch, WHITE, opacity=0.12, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        _, tc = textbox(s, x, int(y0) + Inches(0.1), cw, ch - Inches(0.15), MSO_ANCHOR.MIDDLE)
        add_para(tc, num, 22, RGBColor(0x9d, 0xe6, 0xc9), bold=True, font=HEAD_FONT, align=PP_ALIGN.CENTER, first=True, space_after=0)
        add_para(tc, cap, 11, WHITE, font=BODY_FONT, align=PP_ALIGN.CENTER, line_spacing=1.0)

    # ---- Slide 4: A TESE — QUINTUPLA HÉLICE (signature) --------------------
    s = blank_slide(prs)
    solid_bg(s, BG)
    section_header(s, "A Tese: a Quíntupla Hélice",
                   "Pocket HIDS é o ponto físico onde os cinco motores da inovação sustentável se encontram no território.")
    helices = [
        ("🎓", "Academia", "Faculdades e institutos pesquisando em laboratório vivo, com dados abertos.", PRIMARY),
        ("🚀", "Indústria", "Ateliês de inovação: startups, spin-offs e P&D corporativo.", RGBColor(0x0e, 0x7a, 0x6b)),
        ("🏛️", "Governo", "CONSU e Reitoria: governança e políticas de sustentabilidade.", SECONDARY),
        ("👥", "Sociedade", "Ciência cidadã, transição justa e engajamento da comunidade.", RGBColor(0xb5, 0x5a, 0x1e)),
        ("🌳", "Meio Ambiente", "Agrofloresta, biodiversidade, água e microclima — a base de tudo.", ACCENT),
    ]
    pos = grid_positions(5, 1, Inches(2.35), bottom_margin=Inches(1.55), gap=Inches(0.25))
    for (l, t, w, h), (icon, title, body, acc) in zip(pos, helices):
        c = slide_card_vertical(s, l, t, w, h, acc, icon, title, body)
    # synthesis strip
    sy = rect(s, MARGIN, SH - Inches(1.35), SW - 2*MARGIN, Inches(0.78), PRIMARY, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    _, ts = textbox(s, MARGIN + Inches(0.3), SH - Inches(1.35), SW - 2*MARGIN - Inches(0.6), Inches(0.78), MSO_ANCHOR.MIDDLE)
    add_para(ts, "As cinco hélices não se cruzam em um documento — elas se tocam, fisicamente, "
                 "em uma praça de 3.800 m² que todos atravessam.",
             14.5, WHITE, bold=True, font=HEAD_FONT, align=PP_ALIGN.CENTER, first=True, line_spacing=1.05)

    # ---- Slide 5: DIMENSÕES DA SUSTENTABILIDADE ----------------------------
    s = blank_slide(prs)
    solid_bg(s, BG)
    section_header(s, "As Dimensões da Sustentabilidade",
                   "Cada hélice se traduz em uma dimensão concreta da praça — equilíbrio integrado, não retórica.")
    dims = [
        ("🌿", "Ambiental", "Agrofloresta, jardins de chuva, frutíferas e >60% de área permeável.", "↔ Meio Ambiente", ACCENT),
        ("🤝", "Social", "Acessibilidade universal, anfiteatro de convívio e ciência cidadã.", "↔ Sociedade", RGBColor(0xb5,0x5a,0x1e)),
        ("💡", "Econômica", "Energia solar local, inovação aberta e atração de startups e P&D.", "↔ Indústria", RGBColor(0x0e,0x7a,0x6b)),
        ("🎨", "Cultural", "Arte, iluminação cênica e a expressão da ciência no espaço público.", "↔ Academia", PRIMARY),
        ("🏛️", "Institucional", "Governança climática integrada ao CONSU e à Reitoria.", "↔ Governo", SECONDARY),
        ("📊", "Tecnológica", "Grid de sensores IoT, pergolado fotovoltaico e dados abertos contínuos.", "Eixo transversal", RGBColor(0x33,0x77,0x99)),
    ]
    pos = grid_positions(3, 2, Inches(2.3), bottom_margin=Inches(0.55), gap=Inches(0.28))
    for (l, t, w, h), (icon, title, body, link, acc) in zip(pos, dims):
        c = card(s, l, t, w, h, acc, icon=icon, title=title, body=body, title_size=16, body_size=11.5)
        # link tag at the bottom of the card
        _, lt = textbox(s, l + Inches(0.4), t + h - Inches(0.42), w - Inches(0.6), Inches(0.32), MSO_ANCHOR.MIDDLE)
        add_para(lt, link, 10, acc, bold=True, font=HEAD_FONT, first=True)

    # ---- Slide 6: COMO FUNCIONA --------------------------------------------
    s = blank_slide(prs)
    solid_bg(s, BG)
    section_header(s, "Como Funciona",
                   "Três zonas integradas em 3.800 m² — e um percurso que atravessa o laboratório até o CONSU.")
    zones = [
        ("01 · Convívio & Reunião · 700 m²", "Encontro & Ciência Cidadã",
         ["Praça de chegada e conexão com o CT", "Deck com pergolado solar",
          "Anfiteatro em patamares (60 lugares)", "Agrofloresta e hotel de abelhas"], PRIMARY),
        ("02 · Infraestrutura · 600 m²", "Laboratório Experimental",
         ["Grid de água, energia e dados", "Reservatório pluvial (10 mil L)",
          "Estações meteorológicas completas", "Fibra óptica e sensores IoT"], SECONDARY),
        ("03 · Vitrine · 500 m²", "Demonstração Tecnológica",
         ["Jardins de chuva e biorretenção", "Horta experimental automatizada",
          "Painel digital interativo de dados", "Jardim vertical com irrigação"], ACCENT),
    ]
    pos = grid_positions(3, 1, Inches(2.3), bottom_margin=Inches(1.45), gap=Inches(0.3))
    for (l, t, w, h), (tag, title, bl, acc) in zip(pos, zones):
        card(s, l, t, w, h, acc, tag=tag, title=title, bullets=bl, title_size=16, body_size=11.5)
    # percurso strip
    rect(s, MARGIN, SH - Inches(1.25), SW - 2*MARGIN, Inches(0.72), SECONDARY, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    _, tp = textbox(s, MARGIN + Inches(0.3), SH - Inches(1.25), SW - 2*MARGIN - Inches(0.6), Inches(0.72), MSO_ANCHOR.MIDDLE)
    add_para(tp, "🚶 Os conselheiros chegam ao novo CONSU caminhando ~155 m por dentro do Pocket HIDS — "
                 "um trajeto acessível e sombreado que converte o deslocamento em vivência científica.",
             13.5, WHITE, bold=True, font=HEAD_FONT, align=PP_ALIGN.CENTER, first=True, line_spacing=1.05)

    # ---- Slide 7: A VISÃO (renders) ----------------------------------------
    s = blank_slide(prs)
    solid_bg(s, RGBColor(0x14, 0x1c, 0x1a))
    big_w = Inches(8.4); big_h = Inches(5.0); big_l = MARGIN; big_t = Inches(1.9)
    contain_image(s, hero, big_l, int(big_t), big_w, big_h)
    # title block
    rect(s, MARGIN, Inches(0.62), Inches(0.55), Inches(0.09), ACCENT)
    _, tf = textbox(s, MARGIN, Inches(0.72), Inches(11.5), Inches(1.1))
    add_para(tf, "A Visão", 30, WHITE, bold=True, font=HEAD_FONT, first=True, space_after=2)
    add_para(tf, "Visualizações 3D: Lucas Nakamura Cerejo — base conceitual em evolução.",
             14, RGBColor(0xc9, 0xd2, 0xce), font=BODY_FONT)
    # thumbnails column
    thumbs = [(vis_a, "Praça de chegada"), (vis_b, "Deck & pergolado solar"), (vis_c, "Estudo noturno")]
    tx = big_l + big_w + Inches(0.3)
    tw = SW - tx - MARGIN
    th = Inches(1.5)
    ty = big_t
    for path, cap in thumbs:
        contain_image(s, path, int(tx), int(ty), tw, th)
        _, tc = textbox(s, int(tx), int(ty) + th - Inches(0.02), tw, Inches(0.28))
        add_para(tc, cap, 10.5, RGBColor(0xd6, 0xde, 0xda), font=BODY_FONT, align=PP_ALIGN.CENTER, first=True)
        ty = ty + th + Inches(0.27)

    # ---- Slide 8: IMPACTO MEDIDO & PESQUISA ABERTA -------------------------
    s = blank_slide(prs)
    solid_bg(s, BG)
    section_header(s, "Impacto Medido & Pesquisa Aberta",
                   "O que queremos transformar — medido cientificamente, antes e depois, com dados abertos.")
    goals = [
        ("🌡️", "Temperatura superficial", "Sombreamento e massa verde mitigam o calor das superfícies expostas.", PRIMARY),
        ("💧", "Água pluvial", "Jardins de chuva e biorretenção retêm o escoamento e ampliam a infiltração.", RGBColor(0x33,0x77,0x99)),
        ("🐝", "Biodiversidade", "Agrofloresta, frutíferas e polinizadores nativos enriquecem o gramado homogêneo.", RGBColor(0x0e,0x7a,0x6b)),
        ("🌿", "Microclima", "Conforto térmico e umidade equilibrada ao longo de todo o percurso.", SECONDARY),
        ("🦋", "Fauna da Unicamp", "Abrigo, alimento e corredores ecológicos para a fauna que já habita o campus.", RGBColor(0xb5,0x5a,0x1e)),
        ("🔬", "Integração científica", "Um laboratório vivo que aproxima pesquisa, ensino e comunidade.", ACCENT),
    ]
    pos = grid_positions(3, 2, Inches(2.3), bottom_margin=Inches(1.35), gap=Inches(0.26))
    for (l, t, w, h), (icon, title, body, acc) in zip(pos, goals):
        card(s, l, t, w, h, acc, icon=icon, title=title, body=body, title_size=14, body_size=11)
    # invitation strip
    rect(s, MARGIN, SH - Inches(1.15), SW - 2*MARGIN, Inches(0.66), PRIMARY, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    _, ti = textbox(s, MARGIN + Inches(0.3), SH - Inches(1.15), SW - 2*MARGIN - Inches(0.6), Inches(0.66), MSO_ANCHOR.MIDDLE)
    add_para(ti, "🤝 Convidamos as Faculdades e Institutos da Unicamp a pesquisar no Pocket HIDS "
                 "como sítio experimental real — com dados abertos da transformação do território.",
             13, WHITE, bold=True, font=HEAD_FONT, align=PP_ALIGN.CENTER, first=True, line_spacing=1.05)

    # ---- Slide 9: IMPLEMENTAÇÃO --------------------------------------------
    s = blank_slide(prs)
    solid_bg(s, BG)
    section_header(s, "Implementação",
                   "Execução físico-financeira planejada em 24 meses — três fases encadeadas.")
    phases = [
        ("FASE 01", "Meses 1 – 8", "Infraestrutura Base",
         "Terraplenagem, drenagem e redes de utilidades (água, fibra, energia). Estrutura do deck, pergolado solar e praça de chegada.", PRIMARY),
        ("FASE 02", "Meses 9 – 16", "Instalações Experimentais",
         "Anfiteatro verde, plantio da agrofloresta e bacias de biorretenção. Grid de dados, sensores ambientais e hotel de abelhas.", SECONDARY),
        ("FASE 03", "Meses 17 – 24", "Consolidação & Abertura",
         "Jardins verticais, painel de monitoramento e estações definitivas. Mobiliário acessível, iluminação cênica e abertura pública.", ACCENT),
    ]
    pos = grid_positions(3, 1, Inches(2.3), bottom_margin=Inches(1.45), gap=Inches(0.3))
    for (l, t, w, h), (badge, months, title, body, acc) in zip(pos, phases):
        c = slide.shapes if False else None
        cc = card(s, l, t, w, h, acc, tag=badge + "  ·  " + months, title=title, body=body,
                  title_size=16, body_size=11.5)
    # areas summary strip
    areas = [("3.800 m²", "Gleba total"), ("> 60%", "Área permeável"),
             ("1.000 m²", "Massa verde & jardins de chuva"), ("1.000 m²", "Percurso & praça de chegada")]
    cw = (SW - 2*MARGIN - Inches(0.3)*3) / 4
    x0 = MARGIN
    y0 = SH - Inches(1.3)
    for i, (num, cap) in enumerate(areas):
        x = int(x0 + i * (cw + Inches(0.3)))
        rect(s, x, int(y0), int(cw), Inches(0.78), WHITE, shape=MSO_SHAPE.ROUNDED_RECTANGLE).line.color.rgb = RGBColor(0xe2,0xe0,0xda)
        _, tc = textbox(s, x, int(y0) + Inches(0.06), int(cw), Inches(0.66), MSO_ANCHOR.MIDDLE)
        add_para(tc, num, 18, PRIMARY, bold=True, font=HEAD_FONT, align=PP_ALIGN.CENTER, first=True, space_after=0)
        add_para(tc, cap, 10, TEXT_2, font=BODY_FONT, align=PP_ALIGN.CENTER, line_spacing=1.0)

    # ---- Slide 10: O CONVITE À REITORIA (CTA) ------------------------------
    s = blank_slide(prs)
    cover_image(s, cta_bg)
    rect(s, 0, 0, SW, SH, RGBColor(0x06, 0x1a, 0x14), opacity=0.62)
    rect(s, MARGIN, Inches(0.85), Inches(0.55), Inches(0.09), ACCENT)
    _, tf = textbox(s, MARGIN, Inches(1.0), Inches(11.9), Inches(2.6))
    add_para(tf, "O Convite à Reitoria", 16, RGBColor(0x9d, 0xe6, 0xc9), bold=True, font=HEAD_FONT, first=True, space_after=8)
    add_para(tf, "Vamos construir juntos o primeiro espaço do HIDS que une governança, "
                 "inovação e natureza na Unicamp.", 30, WHITE, bold=True, font=HEAD_FONT, line_spacing=1.05, space_after=8)
    add_para(tf, "O Pocket HIDS é o ponto de partida físico de um distrito sustentável. "
                 "Convidamos a Reitoria a dar esse passo conosco.",
             16, RGBColor(0xe5, 0xee, 0xea), font=BODY_FONT, line_spacing=1.2)
    # three asks
    asks = [
        "O novo CONSU pode integrar o laboratório vivo (ex.: jardim vertical)?",
        "Podemos garantir acessibilidade universal até o CONSU pelo Pocket HIDS?",
        "Como colaborar por um ambiente mais sustentável, integrando CONSU e Pocket HIDS?",
    ]
    pos = grid_positions(3, 1, Inches(4.2), bottom_margin=Inches(1.6), gap=Inches(0.3))
    for i, ((l, t, w, h), q) in enumerate(zip(pos, asks)):
        qc = rect(s, l, t, w, int(h*0.85), WHITE, opacity=0.12, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        _, tq = textbox(s, l + Inches(0.22), t + Inches(0.16), w - Inches(0.44), int(h*0.85) - Inches(0.3))
        add_para(tq, "0" + str(i+1), 20, RGBColor(0x9d, 0xe6, 0xc9), bold=True, font=HEAD_FONT, first=True, space_after=4)
        add_para(tq, q, 13, WHITE, font=BODY_FONT, line_spacing=1.12)
    footer_logos(s)

    prs.save(OUT)
    return prs


def slide_card_vertical(s, l, t, w, h, accent, icon, title, body):
    """Tall card with big icon on top, used for the helix slide."""
    c = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, l, t, w, h)
    c.fill.solid(); c.fill.fore_color.rgb = CARD_BG
    c.line.color.rgb = RGBColor(0xe2, 0xe0, 0xda); c.line.width = Pt(0.75)
    c.shadow.inherit = False
    try:
        c.adjustments[0] = 0.06
    except Exception:
        pass
    # top accent band
    rect(s, l, t, w, Inches(0.14), accent, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    _, tf = textbox(s, l + Inches(0.18), t + Inches(0.3), w - Inches(0.36), h - Inches(0.45))
    add_para(tf, icon, 30, TEXT_1, align=PP_ALIGN.CENTER, first=True, space_after=4)
    add_para(tf, title, 16, accent, bold=True, font=HEAD_FONT, align=PP_ALIGN.CENTER, space_after=6, line_spacing=1.0)
    add_para(tf, body, 11, TEXT_2, align=PP_ALIGN.CENTER, line_spacing=1.12)
    return c


if __name__ == "__main__":
    build()
    print("Wrote", OUT)
