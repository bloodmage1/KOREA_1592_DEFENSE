"""
Generates crisp, high-contrast 64x64 RGBA game UI icons for They Are Billions
style HUD (Resource icons, Infrastructure icons, and Command icons).
"""

import math
import os
from PIL import Image, ImageDraw


OUT_DIR = "godot/assets/icons"


def new_icon():
    return Image.new("RGBA", (64, 64), (0, 0, 0, 0))


def draw_gold():
    img = new_icon(); d = ImageDraw.Draw(img)
    # Stacked gold coins with warm rim highlight
    for cy in (44, 34, 24):
        d.ellipse((12, cy - 9, 52, cy + 9), fill=(185, 130, 22, 255), outline=(72, 46, 8, 255), width=2)
        d.ellipse((14, cy - 11, 50, cy + 5), fill=(248, 206, 72, 255), outline=(140, 95, 14, 255), width=2)
        d.ellipse((21, cy - 8, 43, cy + 1), fill=(255, 232, 130, 255))
    return img


def draw_wood():
    img = new_icon(); d = ImageDraw.Draw(img)
    # Three stacked timber logs
    for (cx, cy) in [(22, 42), (42, 42), (32, 26)]:
        d.rounded_rectangle((cx - 14, cy - 10, cx + 14, cy + 10), radius=6, fill=(116, 72, 34, 255), outline=(48, 28, 12, 255), width=2)
        d.ellipse((cx - 10, cy - 8, cx + 6, cy + 8), fill=(186, 138, 82, 255), outline=(66, 38, 16, 255), width=2)
        d.ellipse((cx - 5, cy - 3, cx + 1, cy + 3), outline=(120, 76, 36, 255), width=1)
    return img


def draw_stone():
    img = new_icon(); d = ImageDraw.Draw(img)
    # Faceted granite stone block
    d.polygon([(12, 46), (20, 18), (44, 14), (54, 36), (44, 52), (18, 52)], fill=(138, 146, 154, 255), outline=(42, 46, 52, 255))
    d.polygon([(20, 18), (44, 14), (48, 28), (24, 30)], fill=(192, 200, 208, 255))
    d.polygon([(12, 46), (24, 30), (48, 28), (44, 52)], fill=(112, 120, 128, 255))
    return img


def draw_iron():
    img = new_icon(); d = ImageDraw.Draw(img)
    # Two dark steel iron ingots
    for off in [(0, 10), (8, -6)]:
        ox, oy = off
        d.polygon([(10+ox, 40+oy), (18+ox, 26+oy), (44+ox, 26+oy), (50+ox, 40+oy)], fill=(96, 108, 122, 255), outline=(28, 34, 42, 255))
        d.polygon([(18+ox, 26+oy), (44+ox, 26+oy), (40+ox, 33+oy), (22+ox, 33+oy)], fill=(168, 184, 202, 255))
    return img


def draw_powder():
    img = new_icon(); d = ImageDraw.Draw(img)
    # Gunpowder bomb / keg with glowing fuse spark
    d.ellipse((14, 22, 50, 56), fill=(48, 46, 52, 255), outline=(18, 18, 22, 255), width=2)
    d.ellipse((20, 27, 34, 39), fill=(96, 94, 104, 255))
    d.rectangle((26, 15, 38, 24), fill=(96, 62, 34, 255), outline=(32, 20, 10, 255), width=2)
    d.line([(32, 15), (42, 8), (50, 12)], fill=(210, 180, 120, 255), width=3)
    d.ellipse((45, 7, 57, 19), fill=(255, 110, 20, 255))
    d.ellipse((48, 10, 54, 16), fill=(255, 240, 120, 255))
    return img


def draw_pop():
    img = new_icon(); d = ImageDraw.Draw(img)
    # Korean military hat / colonist silhouette
    d.ellipse((22, 12, 42, 30), fill=(230, 210, 175, 255), outline=(50, 38, 24, 255), width=2)
    d.polygon([(10, 20), (32, 6), (54, 20)], fill=(54, 62, 74, 255), outline=(20, 22, 26, 255))
    d.rounded_rectangle((14, 32, 50, 56), radius=10, fill=(64, 148, 224, 255), outline=(24, 48, 78, 255), width=2)
    return img


def draw_workers():
    img = new_icon(); d = ImageDraw.Draw(img)
    # Crossed hammer/pickaxe
    d.line([(16, 50), (48, 18)], fill=(154, 100, 48, 255), width=6)
    d.polygon([(34, 10), (54, 30), (48, 36), (28, 16)], fill=(182, 192, 204, 255), outline=(42, 46, 54, 255))
    return img


def draw_food():
    img = new_icon(); d = ImageDraw.Draw(img)
    # Golden rice sheaf / bowl
    d.chord((10, 26, 54, 58), 0, 180, fill=(198, 160, 88, 255), outline=(72, 50, 22, 255), width=2)
    d.ellipse((14, 20, 50, 40), fill=(246, 238, 206, 255), outline=(140, 125, 92, 255), width=2)
    for x in (22, 32, 42):
        d.line([(x, 26), (x + 4, 10)], fill=(235, 192, 54, 255), width=3)
    return img


def draw_morale():
    img = new_icon(); d = ImageDraw.Draw(img)
    # Crimson & Gold Joseon War Flag
    d.line([(16, 10), (16, 56)], fill=(168, 120, 62, 255), width=4)
    d.polygon([(18, 12), (54, 20), (48, 36), (18, 38)], fill=(214, 44, 38, 255), outline=(92, 18, 14, 255))
    d.ellipse((28, 20, 40, 32), fill=(250, 208, 66, 255))
    return img


def draw_cmd_move():
    img = new_icon(); d = ImageDraw.Draw(img)
    d.polygon([(12, 32), (38, 32), (38, 18), (54, 32), (38, 46), (38, 32)], fill=(78, 232, 102, 255), outline=(18, 64, 26, 255))
    d.rectangle((12, 26, 38, 38), fill=(78, 232, 102, 255), outline=(18, 64, 26, 255), width=2)
    return img


def draw_cmd_attack():
    img = new_icon(); d = ImageDraw.Draw(img)
    d.line([(14, 50), (50, 14)], fill=(236, 78, 62, 255), width=6)
    d.line([(14, 14), (50, 50)], fill=(236, 78, 62, 255), width=6)
    d.ellipse((24, 24, 40, 40), outline=(255, 212, 92, 255), width=3)
    return img


def draw_cmd_hold():
    img = new_icon(); d = ImageDraw.Draw(img)
    d.polygon([(32, 10), (52, 18), (48, 42), (32, 56), (16, 42), (12, 18)], fill=(82, 152, 224, 255), outline=(24, 44, 72, 255))
    d.polygon([(32, 16), (45, 22), (42, 39), (32, 49), (22, 39), (19, 22)], fill=(138, 196, 248, 255))
    return img


def draw_cmd_stop():
    img = new_icon(); d = ImageDraw.Draw(img)
    d.polygon([(22, 10), (42, 10), (54, 22), (54, 42), (42, 54), (22, 54), (10, 42), (10, 22)], fill=(208, 62, 52, 255), outline=(68, 18, 14, 255))
    d.rectangle((22, 22, 42, 42), fill=(250, 236, 220, 255))
    return img


def draw_cmd_fire():
    img = new_icon(); d = ImageDraw.Draw(img)
    d.polygon([(32, 8), (48, 28), (46, 48), (32, 56), (18, 48), (16, 28)], fill=(242, 92, 22, 255), outline=(92, 24, 8, 255))
    d.polygon([(32, 20), (41, 34), (38, 48), (32, 52), (26, 48), (23, 34)], fill=(255, 214, 62, 255))
    return img


def draw_cmd_repair():
    img = new_icon(); d = ImageDraw.Draw(img)
    d.line([(16, 48), (46, 18)], fill=(192, 198, 208, 255), width=8)
    d.ellipse((36, 10, 54, 28), fill=(192, 198, 208, 255), outline=(48, 52, 58, 255), width=2)
    d.ellipse((42, 14, 52, 24), fill=(0, 0, 0, 0))
    return img


def draw_cmd_ungarrison():
    img = new_icon(); d = ImageDraw.Draw(img)
    d.rectangle((14, 14, 38, 50), fill=(120, 92, 58, 255), outline=(48, 34, 18, 255), width=2)
    d.polygon([(30, 32), (46, 32), (46, 22), (58, 32), (46, 42), (46, 32)], fill=(248, 210, 72, 255), outline=(72, 50, 12, 255))
    return img


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    gens = {
        "res_gold": draw_gold,
        "res_wood": draw_wood,
        "res_stone": draw_stone,
        "res_iron": draw_iron,
        "res_powder": draw_powder,
        "infra_pop": draw_pop,
        "infra_workers": draw_workers,
        "infra_food": draw_food,
        "infra_morale": draw_morale,
        "cmd_move": draw_cmd_move,
        "cmd_attack": draw_cmd_attack,
        "cmd_hold": draw_cmd_hold,
        "cmd_stop": draw_cmd_stop,
        "cmd_fire": draw_cmd_fire,
        "cmd_repair": draw_cmd_repair,
        "cmd_ungarrison": draw_cmd_ungarrison,
    }
    for name, fn in gens.items():
        fn().save(os.path.join(OUT_DIR, f"{name}.png"))
    print(f"[OK] Generated {len(gens)} crisp 64x64 UI icons -> {OUT_DIR}")


if __name__ == "__main__":
    main()
