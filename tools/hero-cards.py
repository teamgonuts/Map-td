#!/usr/bin/env python3
"""Cards for the 'who are you' choice on the review page: each hero candidate on a toy-map ground.
Usage: python3 tools/hero-cards.py   (needs Pillow; reads the cast renders, writes poc/heroes/<key>.jpg)"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'poc/heroes'
HEROES = {  # key: (render, sky, ground)
    'watch': ('poc/cast/hero_day_watch_big.png', '#F6D9A8', '#E2B46A'),
    'oma': ('assets/sprites/tourist/balcony_oma.png', '#F4C9D6', '#E39AB2'),
    'henk': ('assets/sprites/tourist/houseboat_grump.png', '#BFE6F5', '#7CC8EA'),
    'heron': ('assets/sprites/tourist/heron.png', '#DCE6CC', '#A8D98A'),
    # story cast without a portrait of their own yet: Henk is shown by his cart, the girl by the wheelie-case visitor
    '../story/cast_henk': ('assets/sprites/tourist/rapid_herring_cart.png', '#CFE4F2', '#9CC4E0'),
    '../story/cast_girl': ('assets/sprites/tourist/wheelie_case_dragger.png', '#F7D2CC', '#E58F84'),
}
W, H = 720, 480

def main():
    OUT.mkdir(exist_ok=True)
    for key, (src, sky, ground) in HEROES.items():
        card = Image.new('RGB', (W, H), sky)
        d = ImageDraw.Draw(card)
        d.ellipse((-W * 0.3, H * 0.62, W * 1.3, H * 1.9), fill=ground)
        fig = Image.open(ROOT / src).convert('RGBA')
        box = fig.getbbox()
        fig = fig.crop(box)
        k = (H * 0.86) / fig.height
        fig = fig.resize((round(fig.width * k), round(fig.height * k)), Image.LANCZOS)
        x, y = (W - fig.width) // 2, H - fig.height - round(H * 0.05)
        shadow = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).ellipse((x + fig.width * 0.1, y + fig.height * 0.9, x + fig.width * 0.9, y + fig.height * 1.02), fill=(0, 0, 0, 70))
        card.paste(shadow.filter(ImageFilter.GaussianBlur(10)), (0, 0), shadow.filter(ImageFilter.GaussianBlur(10)))
        card.paste(fig, (x, y), fig)
        out = (OUT / f'{key}.jpg').resolve()
        out.parent.mkdir(exist_ok=True)
        card.save(out, quality=86)
        print('wrote', out)

if __name__ == '__main__':
    main()
