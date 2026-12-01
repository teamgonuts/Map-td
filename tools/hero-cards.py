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

def colour_script():
    """One strip of the story's beats in order, so the slide from toy colour to grey and back can be seen at a glance."""
    frames = ['poc/media/centraal_poster.jpg', 'poc/story/plate_ch1.jpg', 'poc/story/plate_ch2.jpg', 'poc/story/plate_ch3.jpg', 'poc/story/plate_ch4.jpg',
              'poc/story/sb_bridge.jpg', 'poc/story/sb_quiet.jpg', 'poc/story/sb_herring.jpg']
    tw, th, gap = 240, 300, 6
    tiles = []
    for f in frames:
        path = ROOT / f
        if not path.exists():
            print('colour script: missing', f); continue
        im = Image.open(path).convert('RGB')
        k = max(tw / im.width, th / im.height)
        im = im.resize((round(im.width * k) + 1, round(im.height * k) + 1), Image.LANCZOS)
        x, y = (im.width - tw) // 2, (im.height - th) // 2
        tiles.append(im.crop((x, y, x + tw, y + th)))
    if not tiles:
        return
    strip = Image.new('RGB', (len(tiles) * tw + (len(tiles) - 1) * gap, th), '#F1F5EC')
    for i, t in enumerate(tiles):
        strip.paste(t, (i * (tw + gap), 0))
    strip.save(ROOT / 'poc/story/colour_script.jpg', quality=86)
    print('wrote', ROOT / 'poc/story/colour_script.jpg', len(tiles), 'frames')


def story_cast():
    """Henk and the girl have no cards of their own: cut their portraits out of the last storyboard frame."""
    src = ROOT / 'poc/story/sb_herring.jpg'
    if not src.exists():
        print('story cast: missing', src); return
    im = Image.open(src).convert('RGB')
    for name, box in (('cast_henk', (275, 350, 535, 610)), ('cast_girl', (905, 425, 1165, 685))):
        im.crop(box).resize((320, 320), Image.LANCZOS).save(ROOT / f'poc/story/{name}.jpg', quality=88)
        print('wrote', name)


if __name__ == '__main__':
    main()
    story_cast()
    colour_script()
