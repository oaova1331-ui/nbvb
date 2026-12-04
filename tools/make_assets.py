"""Генерирует стикеры (512x512 WEBP), иконки для кнопок (100x100 PNG) и баннеры.
Запуск: python tools/make_assets.py   (нужен Pillow: pip install pillow)
Готовые файлы уже лежат в assets/ — перегенерировать нужно только если меняете дизайн."""
import os, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(ROOT, "assets")
FONTS = ["/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf",
         "/usr/share/fonts/truetype/google-fonts/ofl/firasans/FiraSans-Black.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "C:/Windows/Fonts/arialbd.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"]

def font(size):
    for f in FONTS:
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()

C1, C2, C3 = (124, 58, 237), (37, 99, 235), (34, 211, 238)   # фиолет -> синий -> циан
WHITE = (255, 255, 255)

def grad(size, c_top, c_bot, diag=True):
    w, h = size
    g = Image.new("RGB", size)
    px = g.load()
    for y in range(h):
        for x in range(w):
            t = ((x / w) * 0.5 + (y / h) * 0.5) if diag else y / h
            px[x, y] = tuple(int(c_top[i] + (c_bot[i] - c_top[i]) * t) for i in range(3))
    return g

def shield_points(cx, cy, w, h):
    pts = []
    top = cy - h / 2
    for i in range(0, 41):               # верх с лёгкой выемкой
        t = i / 40
        x = cx - w / 2 + w * t
        y = top + 0.10 * h * (1 - math.sin(t * math.pi)) * 0.6 - 0.0
        pts.append((x, y))
    for i in range(1, 61):               # низ дугой к острию
        t = i / 60
        x = cx + w / 2 - (w / 2) * (1 - (1 - t) ** 1.6) * 1.0
        y = top + 0.30 * h + t * 0.70 * h
        x = cx + (w / 2) * (1 - t ** 1.4) * 1.0
        pts.append((x, y))
    for i in range(1, 61):
        t = 1 - i / 60
        x = cx - (w / 2) * (1 - t ** 1.4)
        y = top + 0.30 * h + t * 0.70 * h
        pts.append((x, y))
    return pts

def shield_layer(S, w, h, cy_off=0):
    """возвращает RGBA слой щита с градиентом и бликом"""
    SS = S * 2
    mask = Image.new("L", (SS, SS), 0)
    d = ImageDraw.Draw(mask)
    cx, cy = SS / 2, SS / 2 + cy_off * 2
    d.polygon(shield_points(cx, cy, w * 2, h * 2), fill=255)
    g = grad((SS, SS), C1, C3)
    lay = Image.new("RGBA", (SS, SS), (0, 0, 0, 0))
    lay.paste(g, (0, 0), mask)
    # светлая внутренняя часть (блик)
    inner = Image.new("L", (SS, SS), 0)
    di = ImageDraw.Draw(inner)
    di.polygon(shield_points(cx, cy, w * 2 * 0.80, h * 2 * 0.80), fill=255)
    hl = Image.new("RGBA", (SS, SS), (255, 255, 255, 0))
    hl_mask = inner.point(lambda v: 38 if v else 0)
    hl.putalpha(hl_mask)
    lay = Image.alpha_composite(lay, hl)
    return lay.resize((S, S), Image.LANCZOS)

def sticker_outline(img, px=14, color=WHITE):
    a = img.split()[3]
    big = a.filter(ImageFilter.MaxFilter(px * 2 + 1))
    big = big.filter(ImageFilter.GaussianBlur(1.2))
    out = Image.new("RGBA", img.size, color + (0,))
    out.putalpha(big)
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sh = big.filter(ImageFilter.GaussianBlur(6)).point(lambda v: int(v * 0.35))
    shadow.putalpha(ImageChops.offset(sh, 0, 6))
    res = Image.alpha_composite(shadow, out)
    return Image.alpha_composite(res, img)

def text_c(d, xy, s, f, fill, anchor="mm", stroke=0, stroke_fill=None):
    d.text(xy, s, font=f, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=stroke_fill)

def pill(img, box, fill, radius=None):
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, radius or (y1 - y0) // 2, fill=fill)

def bolt(d, cx, cy, s, fill):
    pts = [(cx + 0.15 * s, cy - 0.5 * s), (cx - 0.35 * s, cy + 0.08 * s), (cx - 0.02 * s, cy + 0.08 * s),
           (cx - 0.15 * s, cy + 0.5 * s), (cx + 0.38 * s, cy - 0.12 * s), (cx + 0.05 * s, cy - 0.12 * s)]
    d.polygon(pts, fill=fill)

def check(d, cx, cy, s, fill, width):
    d.line([(cx - 0.32 * s, cy + 0.02 * s), (cx - 0.08 * s, cy + 0.28 * s), (cx + 0.36 * s, cy - 0.26 * s)],
           fill=fill, width=width, joint="curve")

def new():
    return Image.new("RGBA", (512, 512), (0, 0, 0, 0))

# ---------- иконки 100x100 ----------
def icon_base(bg_a=C1, bg_b=C2):
    S = 400
    g = grad((S, S), bg_a, bg_b)
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, S - 1, S - 1), 90, fill=255)
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    im.paste(g, (0, 0), m)
    return im, ImageDraw.Draw(im), S

def fin(im):
    return im.resize((100, 100), Image.LANCZOS)

def ic_shield():
    im, d, S = icon_base()
    lay = shield_layer(S, 230, 270, 0)
    d.polygon(shield_points(S / 2, S / 2, 230, 270), fill=WHITE)
    check(d, S / 2, S / 2 + 10, 150, C2, 30)
    return fin(im)

def ic_gift():
    im, d, S = icon_base((34, 197, 94), (22, 163, 74))
    d.rounded_rectangle((90, 190, 310, 330), 14, fill=WHITE)
    d.rounded_rectangle((75, 140, 325, 200), 14, fill=WHITE)
    d.rectangle((185, 140, 215, 330), fill=(34, 197, 94))
    d.ellipse((115, 70, 205, 145), outline=WHITE, width=18)
    d.ellipse((195, 70, 285, 145), outline=WHITE, width=18)
    return fin(im)

def ic_card():
    im, d, S = icon_base()
    d.rounded_rectangle((60, 105, 340, 295), 26, fill=WHITE)
    d.rectangle((60, 140, 340, 178), fill=C2)
    d.rounded_rectangle((90, 225, 180, 255), 8, fill=(180, 190, 220))
    return fin(im)

def ic_key():
    im, d, S = icon_base((245, 158, 11), (217, 119, 6))
    d.ellipse((60, 120, 210, 270), outline=WHITE, width=36)
    d.rectangle((195, 175, 340, 215), fill=WHITE)
    d.rectangle((285, 200, 315, 260), fill=WHITE)
    d.rectangle((325, 200, 350, 245), fill=WHITE)
    return fin(im)

def ic_user():
    im, d, S = icon_base()
    d.ellipse((140, 70, 260, 190), fill=WHITE)
    d.pieslice((80, 210, 320, 450), 180, 360, fill=WHITE)
    return fin(im)

def ic_bolt():
    im, d, S = icon_base((236, 72, 153), C1)
    bolt(d, 200, 200, 280, WHITE)
    return fin(im)

def ic_apple():
    im, d, S = icon_base((60, 60, 70), (20, 20, 28))
    d.ellipse((92, 120, 212, 335), fill=WHITE)
    d.ellipse((188, 120, 308, 335), fill=WHITE)
    d.ellipse((165, 100, 235, 150), fill=(40, 40, 48))          # выемка сверху
    d.ellipse((290, 215, 345, 275), fill=(40, 40, 48))          # «укус»
    d.polygon([(205, 118), (230, 52), (268, 62), (240, 125)], fill=WHITE)  # листик
    return fin(im)

def ic_android():
    im, d, S = icon_base((34, 197, 94), (21, 128, 61))
    d.pieslice((90, 130, 310, 330), 180, 360, fill=WHITE)
    d.rounded_rectangle((90, 215, 310, 300), 20, fill=WHITE)
    d.ellipse((150, 185, 175, 210), fill=(21, 128, 61)); d.ellipse((225, 185, 250, 210), fill=(21, 128, 61))
    d.line([(125, 110), (150, 155)], fill=WHITE, width=10); d.line([(275, 110), (250, 155)], fill=WHITE, width=10)
    return fin(im)

def ic_windows():
    im, d, S = icon_base((14, 165, 233), (37, 99, 235))
    d.polygon([(70, 120), (185, 100), (185, 195), (70, 195)], fill=WHITE)
    d.polygon([(200, 98), (335, 75), (335, 195), (200, 195)], fill=WHITE)
    d.polygon([(70, 208), (185, 208), (185, 302), (70, 282)], fill=WHITE)
    d.polygon([(200, 208), (335, 208), (335, 325), (200, 302)], fill=WHITE)
    return fin(im)

def ic_mac():
    im, d, S = icon_base((148, 163, 184), (71, 85, 105))
    d.rounded_rectangle((70, 90, 330, 265), 18, fill=WHITE)
    d.rounded_rectangle((85, 105, 315, 250), 8, fill=(71, 85, 105))
    d.polygon([(150, 265), (250, 265), (275, 315), (125, 315)], fill=WHITE)
    return fin(im)

def ic_linux():
    im, d, S = icon_base((250, 204, 21), (202, 138, 4))
    d.ellipse((120, 60, 280, 340), fill=(30, 30, 36))
    d.ellipse((150, 170, 250, 330), fill=WHITE)
    d.ellipse((165, 105, 195, 140), fill=WHITE); d.ellipse((205, 105, 235, 140), fill=WHITE)
    d.polygon([(165, 150), (235, 150), (200, 185)], fill=(250, 204, 21))
    return fin(im)

def ic_tv():
    im, d, S = icon_base((168, 85, 247), (109, 40, 217))
    d.rounded_rectangle((60, 90, 340, 280), 20, fill=WHITE)
    d.rounded_rectangle((78, 108, 322, 262), 10, fill=(109, 40, 217))
    d.rectangle((170, 280, 230, 315), fill=WHITE); d.rounded_rectangle((120, 310, 280, 330), 8, fill=WHITE)
    return fin(im)

def ic_help():
    im, d, S = icon_base()
    text_c(d, (S / 2, S / 2 + 8), "?", font(260), WHITE)
    return fin(im)

def ic_info():
    im, d, S = icon_base((6, 182, 212), (37, 99, 235))
    text_c(d, (S / 2, S / 2 + 8), "i", font(260), WHITE)
    return fin(im)

def ic_users():
    im, d, S = icon_base((244, 114, 182), (190, 24, 93))
    for cx, r in ((150, 55), (260, 55)):
        d.ellipse((cx - r, 100, cx + r, 100 + 2 * r), fill=WHITE)
    d.pieslice((60, 230, 240, 410), 180, 360, fill=WHITE)
    d.pieslice((170, 230, 350, 410), 180, 360, fill=WHITE)
    return fin(im)

def ic_back():
    im, d, S = icon_base((100, 116, 139), (51, 65, 85))
    d.line([(250, 90), (140, 200), (250, 310)], fill=WHITE, width=44, joint="curve")
    return fin(im)

def ic_support():
    im, d, S = icon_base()
    d.rounded_rectangle((60, 90, 340, 270), 50, fill=WHITE)
    d.polygon([(120, 260), (110, 340), (200, 265)], fill=WHITE)
    for x in (130, 200, 270):
        d.ellipse((x - 16, 165, x + 16, 197), fill=C2)
    return fin(im)

def ic_globe():
    im, d, S = icon_base((6, 182, 212), (37, 99, 235))
    d.ellipse((70, 70, 330, 330), outline=WHITE, width=24)
    d.ellipse((140, 70, 260, 330), outline=WHITE, width=18)
    d.line([(70, 200), (330, 200)], fill=WHITE, width=18)
    return fin(im)

def ic_star():
    im, d, S = icon_base((250, 204, 21), (234, 138, 4))
    pts = []
    for i in range(10):
        r = 130 if i % 2 == 0 else 55
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((200 + r * math.cos(a), 205 + r * math.sin(a)))
    d.polygon(pts, fill=WHITE)
    return fin(im)

def ic_crypto():
    im, d, S = icon_base((34, 197, 94), (6, 95, 70))
    d.ellipse((75, 75, 325, 325), outline=WHITE, width=26)
    text_c(d, (200, 215), "T", font(170), WHITE)
    d.rectangle((120, 150, 280, 172), fill=WHITE)
    return fin(im)

ICONS = {"shield": ic_shield, "gift": ic_gift, "card": ic_card, "key": ic_key, "user": ic_user,
         "bolt": ic_bolt, "apple": ic_apple, "android": ic_android, "windows": ic_windows,
         "mac": ic_mac, "linux": ic_linux, "tv": ic_tv, "help": ic_help, "info": ic_info,
         "users": ic_users, "back": ic_back, "support": ic_support, "globe": ic_globe,
         "star": ic_star, "crypto": ic_crypto}

def main():
    sys_path = os.path.dirname(os.path.abspath(__file__))
    import sys
    sys.path.insert(0, sys_path)
    import sticker_art
    for sub in ("stickers", "emoji", "banners"):
        os.makedirs(os.path.join(A, sub), exist_ok=True)
    for name, fn in ICONS.items():
        fn().save(os.path.join(A, "emoji", name + ".png"))
    sticker_art.build(A)
    print("OK: 7 стикеров |", len(ICONS), "иконок | 5 баннеров")


if __name__ == "__main__":
    main()
