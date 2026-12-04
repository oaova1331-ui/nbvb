# -*- coding: utf-8 -*-
"""Стикеры и баннеры в стиле «тёмный неон»: стеклянные щиты, свечение, чёткие символы."""
import math, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops, ImageOps

CYAN, VIOLET, PINK = (34, 211, 238), (124, 58, 237), (236, 72, 153)
GREEN, GREEN2 = (52, 232, 140), (16, 185, 129)
RED, ORANGE = (255, 82, 99), (255, 160, 60)
GOLD, GOLD2 = (255, 214, 102), (245, 158, 11)
DARK1, DARK2 = (10, 12, 38), (28, 24, 84)
WHITE = (255, 255, 255)
FONTS = ["/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf",
         "/usr/share/fonts/truetype/google-fonts/ofl/firasans/FiraSans-Black.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "C:/Windows/Fonts/arialbd.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"]
SS = 1024          # рабочее разрешение (потом ужимается до 512)


def font(size):
    for f in FONTS:
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def lin_grad(size, stops, angle=45):
    """Линейный градиент по 2-3 цветам."""
    w, h = size
    v = Image.linear_gradient("L").resize((w, h))
    hz = v.rotate(90).transpose(Image.FLIP_LEFT_RIGHT).resize((w, h))
    t = Image.blend(v, hz, 0.5) if angle else v
    if len(stops) == 2:
        return ImageOps.colorize(t, stops[0], stops[1]).convert("RGBA")
    return ImageOps.colorize(t, stops[0], stops[2], mid=stops[1]).convert("RGBA")


def paint(mask, stops, alpha=255):
    """Заливает маску градиентом -> RGBA слой."""
    lay = Image.new("RGBA", mask.size, (0, 0, 0, 0))
    lay.paste(lin_grad(mask.size, stops), (0, 0), mask.point(lambda v: v * alpha // 255))
    return lay


def solid(mask, color, alpha=255):
    lay = Image.new("RGBA", mask.size, color + (0,))
    lay.putalpha(mask.point(lambda v: v * alpha // 255))
    return lay


def glow(mask, color, radius, strength=1.0):
    g = mask.filter(ImageFilter.GaussianBlur(radius)).point(lambda v: min(255, int(v * strength)))
    return solid(g, color)


def canvas():
    return Image.new("RGBA", (SS, SS), (0, 0, 0, 0))


def bez(p0, p1, p2, p3, n=40):
    out = []
    for i in range(n + 1):
        t = i / n
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t ** 2, t ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


def shield_poly(cx, cy, w, h):
    def P(x, y):
        return (cx + (x - 0.5) * w, cy + (y - 0.5) * h)
    pts = bez(P(0.5, 0.0), P(0.62, 0.07), P(0.80, 0.11), P(0.94, 0.12), 24)       # верх вправо
    pts += bez(P(0.94, 0.12), P(0.96, 0.55), P(0.80, 0.84), P(0.5, 1.0), 40)[1:]   # вправо-вниз к острию
    pts += bez(P(0.5, 1.0), P(0.20, 0.84), P(0.04, 0.55), P(0.06, 0.12), 40)[1:]   # влево-вверх
    pts += bez(P(0.06, 0.12), P(0.20, 0.11), P(0.38, 0.07), P(0.5, 0.0), 24)[1:]
    return pts


def mask_poly(pts):
    m = Image.new("L", (SS, SS), 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    return m


def shield(cy=470, w=720, h=800, rim=(CYAN, VIOLET, PINK), inner=(DARK2, DARK1), glow_c=VIOLET):
    """Стеклянный щит: свечение, градиентная кайма, тёмная заливка, блик."""
    L = canvas()
    outer = mask_poly(shield_poly(SS / 2, cy, w, h))
    L = Image.alpha_composite(L, glow(outer, glow_c, 38, 1.6))
    L = Image.alpha_composite(L, paint(outer, rim))
    inn = mask_poly(shield_poly(SS / 2, cy, w * 0.925, h * 0.935))
    L = Image.alpha_composite(L, paint(inn, inner))
    # внутренняя тонкая линия
    ring = ImageChops.subtract(inn, mask_poly(shield_poly(SS / 2, cy, w * 0.885, h * 0.90)))
    L = Image.alpha_composite(L, solid(ring, WHITE, 40))
    # блик по верхней левой части
    sheen = Image.new("L", (SS, SS), 0)
    ImageDraw.Draw(sheen).polygon([(0, 0), (SS, 0), (SS * 0.55, SS), (0, SS * 0.75)], fill=255)
    sheen = ImageChops.multiply(sheen.filter(ImageFilter.GaussianBlur(60)), inn).point(lambda v: v * 38 // 255)
    L = Image.alpha_composite(L, solid(sheen, WHITE))
    return L, inn


def text_mask(txt, size, xy, anchor="mm", spacing=0):
    m = Image.new("L", (SS, SS), 0)
    d = ImageDraw.Draw(m)
    f = font(size)
    if not spacing:
        d.text(xy, txt, font=f, fill=255, anchor=anchor)
    else:
        widths = [d.textlength(c, font=f) for c in txt]
        total = sum(widths) + spacing * (len(txt) - 1)
        x = xy[0] - total / 2
        for c, wd in zip(txt, widths):
            d.text((x, xy[1]), c, font=f, fill=255, anchor="lm")
            x += wd + spacing
    return m


def neon(L, mask, stops, glow_c, gl=26):
    L = Image.alpha_composite(L, glow(mask, glow_c, gl, 1.4))
    return Image.alpha_composite(L, paint(mask, stops))


def label(L, txt, y=905, size=64, spacing=10, stops=(CYAN, VIOLET)):
    """Стеклянная плашка с градиентной рамкой."""
    tm = text_mask(txt, size, (SS / 2, y), spacing=spacing)
    bbox = tm.getbbox()
    pad_x, pad_y = 58, 30
    box = (bbox[0] - pad_x, bbox[1] - pad_y, bbox[2] + pad_x, bbox[3] + pad_y)
    rr = (box[3] - box[1]) // 2
    outer = Image.new("L", (SS, SS), 0)
    ImageDraw.Draw(outer).rounded_rectangle(box, rr, fill=255)
    inner = Image.new("L", (SS, SS), 0)
    ImageDraw.Draw(inner).rounded_rectangle((box[0] + 5, box[1] + 5, box[2] - 5, box[3] - 5), rr - 5, fill=255)
    L = Image.alpha_composite(L, glow(outer, stops[1], 18, 0.9))
    L = Image.alpha_composite(L, paint(outer, list(stops)))
    L = Image.alpha_composite(L, solid(inner, (12, 12, 40), 255))
    return Image.alpha_composite(L, solid(tm, WHITE))


def poly_line(pts, width, joint=True):
    m = Image.new("L", (SS, SS), 0)
    d = ImageDraw.Draw(m)
    d.line(pts, fill=255, width=width, joint="curve" if joint else None)
    r = width // 2
    for x, y in (pts[0], pts[-1]):
        d.ellipse((x - r, y - r, x + r, y + r), fill=255)
    return m


def bolt_mask(cx, cy, s):
    m = Image.new("L", (SS, SS), 0)
    pts = [(cx + 0.18 * s, cy - 0.52 * s), (cx - 0.36 * s, cy + 0.08 * s), (cx - 0.02 * s, cy + 0.08 * s),
           (cx - 0.16 * s, cy + 0.52 * s), (cx + 0.40 * s, cy - 0.12 * s), (cx + 0.05 * s, cy - 0.12 * s)]
    ImageDraw.Draw(m).polygon(pts, fill=255)
    return m


def finish(L, name, out_dir):
    im = L.resize((512, 512), Image.LANCZOS)
    im.save(os.path.join(out_dir, name + ".webp"), "WEBP", quality=96)
    im.save(os.path.join(out_dir, name + ".png"))


# ───────────── стикеры ─────────────
def s_logo():
    L, inn = shield()
    b = text_mask("A", 470, (SS / 2 - 22, 465))
    L = neon(L, b, (WHITE, CYAN), CYAN, 30)
    L = neon(L, bolt_mask(640, 330, 190), (GOLD, ORANGE), ORANGE, 22)
    return label(L, "ASTRA VPN", size=62, spacing=12)


def s_hello():
    """Щит с глобусом-сетью: «добро пожаловать»."""
    L, inn = shield()
    cx, cy, r = SS / 2, 450, 215
    ring = Image.new("L", (SS, SS), 0)
    d = ImageDraw.Draw(ring)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=255, width=20)
    d.ellipse((cx - r * 0.48, cy - r, cx + r * 0.48, cy + r), outline=255, width=14)
    d.line([(cx - r, cy), (cx + r, cy)], fill=255, width=14)
    d.arc((cx - r, cy - r * 0.55, cx + r, cy + r * 0.55), 0, 180, fill=255, width=12)
    d.arc((cx - r, cy - r * 0.55 - 10, cx + r, cy + r * 0.55 - 10), 180, 360, fill=255, width=12)
    L = neon(L, ring, (CYAN, WHITE), CYAN, 26)
    dots = Image.new("L", (SS, SS), 0)
    dd = ImageDraw.Draw(dots)
    for ang, rr in ((200, 1.0), (320, 1.0), (60, 1.0), (130, 0.5)):
        x, y = cx + math.cos(math.radians(ang)) * r * rr, cy + math.sin(math.radians(ang)) * r * rr
        dd.ellipse((x - 24, y - 24, x + 24, y + 24), fill=255)
    L = neon(L, dots, (GOLD, ORANGE), ORANGE, 18)
    return label(L, "WELCOME", size=62, spacing=12)


def s_ok():
    L, inn = shield(rim=(GREEN, CYAN, VIOLET), glow_c=GREEN2)
    ck = poly_line([(330, 470), (460, 600), (710, 330)], 88)
    L = neon(L, ck, (WHITE, GREEN), GREEN, 30)
    return label(L, "CONNECTED", size=58, spacing=10, stops=(GREEN, CYAN))


def s_expired():
    L, inn = shield(rim=(ORANGE, RED, PINK), glow_c=RED)
    bar = Image.new("L", (SS, SS), 0)
    d = ImageDraw.Draw(bar)
    d.rounded_rectangle((SS / 2 - 40, 270, SS / 2 + 40, 560), 40, fill=255)
    d.ellipse((SS / 2 - 50, 610, SS / 2 + 50, 710), fill=255)
    L = neon(L, bar, (WHITE, ORANGE), RED, 30)
    return label(L, "EXPIRED", size=62, spacing=12, stops=(ORANGE, RED))


def s_key():
    L = canvas()
    cx, cy = 330, 400
    head = Image.new("L", (SS, SS), 0)
    d = ImageDraw.Draw(head)
    d.ellipse((cx - 190, cy - 190, cx + 190, cy + 190), fill=255)
    d.ellipse((cx - 85, cy - 85, cx + 85, cy + 85), fill=0)
    shaft = Image.new("L", (SS, SS), 0)
    d = ImageDraw.Draw(shaft)
    d.rounded_rectangle((cx + 120, cy - 52, 900, cy + 52), 50, fill=255)
    d.rounded_rectangle((690, cy + 30, 770, cy + 190), 24, fill=255)
    d.rounded_rectangle((810, cy + 30, 890, cy + 150), 24, fill=255)
    key = ImageChops.lighter(head, shaft)
    L = neon(L, key, (GOLD, GOLD2), ORANGE, 34)
    hl = ImageChops.multiply(key, Image.linear_gradient("L").resize((SS, SS)).transpose(Image.FLIP_TOP_BOTTOM)).point(lambda v: v // 4)
    L = Image.alpha_composite(L, solid(hl, WHITE))
    return label(L, "YOUR KEY", size=62, spacing=12, y=800, stops=(GOLD, ORANGE))


def s_gift():
    L = canvas()
    box = Image.new("L", (SS, SS), 0)
    d = ImageDraw.Draw(box)
    d.rounded_rectangle((220, 430, 804, 800), 40, fill=255)
    d.rounded_rectangle((180, 340, 844, 450), 34, fill=255)
    L = Image.alpha_composite(L, glow(box, VIOLET, 36, 1.3))
    L = Image.alpha_composite(L, paint(box, (VIOLET, (84, 60, 220), CYAN)))
    rib = Image.new("L", (SS, SS), 0)
    d = ImageDraw.Draw(rib)
    d.rectangle((SS / 2 - 48, 340, SS / 2 + 48, 800), fill=255)
    bow = Image.new("L", (SS, SS), 0)
    d = ImageDraw.Draw(bow)
    d.ellipse((330, 190, 520, 350), outline=255, width=44)
    d.ellipse((504, 190, 694, 350), outline=255, width=44)
    d.ellipse((470, 270, 554, 354), fill=255)
    L = neon(L, ImageChops.lighter(rib, bow), (GOLD, GOLD2), ORANGE, 20)
    return label(L, "3 DAYS FREE", size=56, spacing=8, y=640, stops=(PINK, VIOLET))


def s_fast():
    L = canvas()
    cx, cy, r = SS / 2, 470, 360
    disc = Image.new("L", (SS, SS), 0)
    ImageDraw.Draw(disc).ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    L = Image.alpha_composite(L, glow(disc, CYAN, 40, 1.4))
    L = Image.alpha_composite(L, paint(disc, (CYAN, VIOLET, PINK)))
    inner = Image.new("L", (SS, SS), 0)
    ImageDraw.Draw(inner).ellipse((cx - r + 24, cy - r + 24, cx + r - 24, cy + r - 24), fill=255)
    L = Image.alpha_composite(L, paint(inner, (DARK2, DARK1)))
    arc = Image.new("L", (SS, SS), 0)
    ImageDraw.Draw(arc).arc((cx - 290, cy - 290, cx + 290, cy + 290), 150, 390, fill=255, width=26)
    L = neon(L, arc, (CYAN, WHITE), CYAN, 22)
    L = neon(L, bolt_mask(cx, cy + 10, 340), (GOLD, ORANGE), ORANGE, 26)
    return label(L, "FAST", size=64, spacing=18, stops=(CYAN, VIOLET))


STICKERS = {"logo": s_logo, "hello": s_hello, "gift": s_gift, "ok": s_ok, "key": s_key, "fast": s_fast, "sad": s_expired}


# ───────────── баннеры ─────────────
def banner(title, subtitle, name, out_dir):
    W, H = 1280, 640
    im = lin_grad((W, H), [(14, 10, 48), (22, 20, 92), (8, 40, 120)]).convert("RGBA")
    for cx, cy, r, col in ((1040, 120, 340, VIOLET + (90,)), (200, 580, 300, CYAN + (60,)), (760, 720, 260, PINK + (50,))):
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse((cx - r, cy - r, cx + r, cy + r), fill=col)
        im = Image.alpha_composite(im, g.filter(ImageFilter.GaussianBlur(90)))
    d = ImageDraw.Draw(im, "RGBA")
    for x in range(0, W, 80):
        d.line([(x, 0), (x, H)], fill=(255, 255, 255, 7))
    for y in range(0, H, 80):
        d.line([(0, y), (W, y)], fill=(255, 255, 255, 7))
    L, _ = shield(cy=SS * 0.47, w=640, h=720)
    b = text_mask("A", 420, (SS / 2 - 20, 450))
    L = neon(L, b, (WHITE, CYAN), CYAN, 28)
    L = neon(L, bolt_mask(630, 330, 170), (GOLD, ORANGE), ORANGE, 20)
    sh = L.crop((SS // 2 - 450, 40, SS // 2 + 450, 40 + 900)).resize((520, 520), Image.LANCZOS)
    im.alpha_composite(sh, (730, 60))
    d = ImageDraw.Draw(im, "RGBA")
    d.text((84, 190), title, font=font(104), fill=WHITE)
    d.text((88, 330), subtitle, font=font(40), fill=(190, 210, 255))
    im.convert("RGB").save(os.path.join(out_dir, name + ".jpg"), quality=93)


def build(assets_dir):
    sd = os.path.join(assets_dir, "stickers")
    bd = os.path.join(assets_dir, "banners")
    for n, fn in STICKERS.items():
        finish(fn(), n, sd)
    for t, s, n in (("ASTRA VPN", "Быстрый и безопасный интернет", "main"), ("ТАРИФЫ", "Выберите подписку", "plans"),
                    ("УСТАНОВКА", "Подключение за 1 минуту", "guide"), ("ПРОФИЛЬ", "Ваша подписка и ключ", "profile"),
                    ("ДРУЗЬЯМ", "Приглашайте — получайте дни", "ref")):
        banner(t, s, n, bd)
