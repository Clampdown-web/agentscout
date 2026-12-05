#!/usr/bin/env python3
"""Generate neon sponsor-tier card graphics for the draft relaunch page. Not published."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageColor

OUT = Path("/workspace/sponsor-relaunch/assets")
LOGO = OUT / "agentscout-logo.png"
FONT = "/usr/share/fonts/truetype/sand-box/google/Inter/Inter-VariableFont_opsz,wght.ttf"
BG = (7, 10, 20)          # #070a14
CARD = (13, 18, 34)       # #0d1222
W, H = 1080, 1080

def font(size, weight=600):
    return ImageFont.truetype(FONT, size=size)

def hex_rgb(h):
    return ImageColor.getrgb(h)

def rounded_mask(size, radius):
    m = Image.new("L", size, 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle((0, 0, size[0]-1, size[1]-1), radius=radius, fill=255)
    return m

def glow_rect(base, box, color, radius, spread=18, blur=18, alpha=140):
    layer = Image.new("RGBA", base.size, (0,0,0,0))
    d = ImageDraw.Draw(layer)
    r,g,b = color[:3]
    # slightly expanded
    x0,y0,x1,y1 = box
    d.rounded_rectangle((x0-2,y0-2,x1+2,y1+2), radius=radius, outline=(r,g,b,alpha), width=spread)
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    return Image.alpha_composite(base, layer)

def wrap(draw, text, fnt, max_w):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=fnt) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [text]

def draw_card(spec):
    color = hex_rgb(spec["color"])
    img = Image.new("RGBA", (W, H), (*BG, 255))
    # subtle grid
    grid = Image.new("RGBA", (W, H), (0,0,0,0))
    gd = ImageDraw.Draw(grid)
    for x in range(0, W, 32):
        gd.line((x, 0, x, H), fill=(255,255,255,10))
    for y in range(0, H, 32):
        gd.line((0, y, W, y), fill=(255,255,255,10))
    img = Image.alpha_composite(img, grid)

    margin = 48
    box = (margin, margin, W-margin, H-margin)
    # glow then card
    img = glow_rect(img, box, color, radius=48, spread=10, blur=22, alpha=200)
    img = glow_rect(img, box, color, radius=48, spread=4, blur=8, alpha=220)

    card = Image.new("RGBA", (W, H), (0,0,0,0))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle(box, radius=44, fill=(*CARD, 255), outline=(*color, 255), width=5)
    img = Image.alpha_composite(img, card)
    d = ImageDraw.Draw(img)

    # inner padding
    x = margin + 56
    y = margin + 52
    inner_r = W - margin - 56

    # pills
    pill_font = font(22, 700)
    left_label = spec["pill"].upper()
    right_label = spec["badge"].upper()
    pad_x, pad_y = 22, 10
    lw = d.textlength(left_label, font=pill_font)
    lbox = (x, y, x + lw + pad_x*2, y + 44)
    d.rounded_rectangle(lbox, radius=22, outline=(*color, 255), width=3)
    d.text((x+pad_x, y+8), left_label, font=pill_font, fill=(*color, 255))

    rw = d.textlength(right_label, font=pill_font)
    rbox = (inner_r - rw - pad_x*2, y, inner_r, y + 44)
    # Solid neon pill with dark text so the badge stays readable
    d.rounded_rectangle(rbox, radius=22, fill=(*color, 255), outline=(*color, 255), width=2)
    d.text((inner_r - rw - pad_x, y+8), right_label, font=pill_font, fill=(7, 10, 20, 255))

    y += 86
    title_f = font(52, 800)
    for line in wrap(d, spec["title"], title_f, inner_r - x):
        d.text((x, y), line, font=title_f, fill=(255,255,255,255))
        y += 62
    y += 4
    sub_f = font(26, 500)
    d.text((x, y), spec["sub"], font=sub_f, fill=(170, 184, 210, 255))
    y += 62

    # price box
    price_box = (x, y, inner_r, y + 168)
    img = glow_rect(img, price_box, color, radius=28, spread=3, blur=10, alpha=120)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(price_box, radius=28, outline=(*color, 255), width=3, fill=(10, 14, 28, 255))
    pf = font(92, 800)
    d.text((x+36, y+22), spec["price"], font=pf, fill=(*color, 255))
    # price may be like $99 — measure
    pw = d.textlength(spec["price"], font=pf)
    meta_f = font(24, 500)
    meta_x = x + 36 + pw + 24
    # wrap meta to the right of price if space, else below
    meta_lines = wrap(d, spec["meta"], meta_f, inner_r - meta_x - 20)
    if meta_x + d.textlength(meta_lines[0], font=meta_f) > inner_r - 8:
        my = y + 118
        mx = x + 36
        meta_lines = wrap(d, spec["meta"], meta_f, inner_r - x - 56)
    else:
        my = y + 48
        mx = meta_x
    for i, line in enumerate(meta_lines):
        d.text((mx, my + i*30), line, font=meta_f, fill=(190, 200, 220, 255))

    y = y + 168 + 36
    # bullets
    bf = font(26, 500)
    check_f = font(28, 700)
    for bullet in spec["bullets"]:
        by = y
        # pill row
        row = (x, y, inner_r, y + 70)
        d.rounded_rectangle(row, radius=20, outline=(40, 50, 80, 255), width=2, fill=(16, 22, 40, 255))
        d.text((x+22, y+18), "✓", font=check_f, fill=(*color, 255))
        # maybe wrap
        lines = wrap(d, bullet, bf, inner_r - x - 90)
        if len(lines) == 1:
            d.text((x+58, y+18), lines[0], font=bf, fill=(235, 240, 250, 255))
            y += 82
        else:
            # taller row - redraw roughly
            # leave as two lines inside
            d.text((x+58, y+8), lines[0], font=bf, fill=(235, 240, 250, 255))
            d.text((x+58, y+36), lines[1], font=bf, fill=(235, 240, 250, 255))
            y += 82

    # footer
    y = H - margin - 86
    d.line((x, y, inner_r, y), fill=(50, 60, 90, 255), width=2)
    y += 18
    # logo
    logo = Image.open(LOGO).convert("RGBA")
    logo.thumbnail((56, 56), Image.Resampling.LANCZOS)
    # footer text
    built_f = font(22, 600)
    d.text((x, y+14), "built by", font=built_f, fill=(160, 170, 190, 255))
    bw = d.textlength("built by", font=built_f)
    img.paste(logo, (x + int(bw) + 14, y-2), logo)
    url_f = font(22, 600)
    url = "agentscouthq.com/sponsor.html"
    uw = d.textlength(url, font=url_f)
    d.text((inner_r - uw, y+16), url, font=url_f, fill=(*color, 255))

    out = OUT / spec["file"]
    img.convert("RGB").save(out, "PNG", optimize=True)
    print("wrote", out, out.stat().st_size)

CARDS = [
    dict(
        file="card-weekly-sitewide-99.png",
        color="#ec4899",
        pill="Sitewide sponsor · weekly",
        badge="Live price",
        title="Weekly Sitewide Sponsor",
        sub="Exclusive sponsored banner for 7 days",
        price="$99",
        meta="per week · existing checkout",
        bullets=[
            "Sponsored banner across the site for 7 days",
            "Clearly labeled Sponsored, with sponsored links",
            "A mention in the weekly email (7 subscribers today)",
            "Posts on @AgentScoutHQ and @clampdown19",
        ],
    ),
    dict(
        file="card-monthly-sitewide-349.png",
        color="#6366f1",
        pill="Sitewide sponsor · monthly",
        badge="Suggestion",
        title="Monthly Sitewide Sponsor",
        sub="Four weeks of the exclusive banner",
        price="$349",
        meta="per month · suggestion only",
        bullets=[
            "Four weeks of the sitewide sponsored banner",
            "A mention in each weekly email that month",
            "Clearly labeled Sponsored, with sponsored links",
            "A little less than four separate $99 weeks",
        ],
    ),
    dict(
        file="card-guide-mention-149.png",
        color="#0ea5e9",
        pill="Sponsored mention · one-time",
        badge="Suggestion",
        title="Sponsored Guide Mention",
        sub="One agreed guide or task page",
        price="$149",
        meta="one-time · suggestion only",
        bullets=[
            "A labeled sponsored mention in one agreed page",
            "Links marked rel=sponsored; rankings stay unpaid",
            "Your logo, short blurb, and link, as approved",
            "Priced above the $49 pin and one $99 week",
        ],
    ),
    dict(
        file="card-launch-bundle-499.png",
        color="#14b8a6",
        pill="Launch bundle · monthly",
        badge="Suggestion",
        title="Launch Month Bundle",
        sub="Sitewide month + one guide mention",
        price="$499",
        meta="one-time for the month · suggestion only",
        bullets=[
            "Everything in the monthly sitewide sponsor",
            "One sponsored guide or task-page mention",
            "Scheduled posts on both X accounts",
            "A premium launch package, not a Bot Store item",
        ],
    ),
]

if __name__ == "__main__":
    for spec in CARDS:
        draw_card(spec)
