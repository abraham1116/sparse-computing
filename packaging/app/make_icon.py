"""Draws the macOS app icon: the logo on a paper-coloured rounded square (Apple's template: 824 px tile on a 1024 px canvas,
corner radius about 185 px) with a soft shadow and transparent corners."""
from PIL import Image, ImageDraw, ImageFilter
K = 4                                   # supersampling
W = 1024 * K
img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
tile = (100 * K, 100 * K, 924 * K, 924 * K)
shadow = Image.new("RGBA", (W, W), (0, 0, 0, 0))
ImageDraw.Draw(shadow).rounded_rectangle((tile[0], tile[1] + 12 * K, tile[2], tile[3] + 12 * K), radius=185 * K, fill=(18, 35, 63, 90))
shadow = shadow.filter(ImageFilter.GaussianBlur(14 * K))
img = Image.alpha_composite(img, shadow)
d = ImageDraw.Draw(img)
d.rounded_rectangle(tile, radius=185 * K, fill=(246, 244, 236, 255), outline=(18, 35, 63, 40), width=2 * K)
size = 600 * K
ox = (W - size) // 2
s = size / 64
def P(x, y): return (ox + x * s, ox + y * s)
ink = (18, 35, 63, 255)
grey = (18, 35, 63, int(255 * .28))
dots = Image.new("RGBA", (W, W), (0, 0, 0, 0)); dd = ImageDraw.Draw(dots)
for cx, cy in ((14, 14), (32, 14), (50, 32), (14, 32), (14, 50), (32, 50)):
    x, y = P(cx, cy); dd.ellipse((x - 4 * s, y - 4 * s, x + 4 * s, y + 4 * s), fill=grey)
img = Image.alpha_composite(img, dots)
d = ImageDraw.Draw(img)
d.line([P(50, 14), P(32, 32), P(50, 50)], fill=ink, width=int(3 * s), joint="curve")
for cx, cy in ((50, 14), (32, 32), (50, 50)):
    x, y = P(cx, cy); d.ellipse((x - 6 * s, y - 6 * s, x + 6 * s, y + 6 * s), fill=ink)
for cx, cy in ((50, 14), (50, 50)):                      # round the ends of the stroke
    pass
img.resize((1024, 1024), Image.LANCZOS).save("icon-mac.png")
