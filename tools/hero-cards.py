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
    frames = ['poc/media/centraal_poster.jpg', 'poc/story/plate_mon.jpg', 'poc/story/plate_tue.jpg', 'poc/story/plate_wed.jpg', 'poc/story/plate_thu.jpg',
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
        x, y = (im.width - tw) // 2, (im.height - th) // 3  # a little above centre: the plates carry speech bubbles at the bottom
        tiles.append(im.crop((x, y, x + tw, y + th)))
    if not tiles:
        return
    strip = Image.new('RGB', (len(tiles) * tw + (len(tiles) - 1) * gap, th), '#F1F5EC')
    for i, t in enumerate(tiles):
        strip.paste(t, (i * (tw + gap), 0))
    strip.save(ROOT / 'poc/story/colour_script.jpg', quality=86)
    print('wrote', ROOT / 'poc/story/colour_script.jpg', len(tiles), 'frames')


def locators():
    """Where in the city each day happens: the week map with one neighbourhood lit. Needs poc/story/map_week.jpg from tools/storyboard-plates.mjs."""
    src = ROOT / 'poc/story/map_week.jpg'
    if not src.exists():
        print('locators: missing', src); return
    week = Image.open(src).convert('RGB'); W, H = week.size
    px = lambda lon, lat: (W / 2 + (lon - 4.8915) * 111320 * 0.6105 / 2.6286, H / 2 - (lat - 52.3728) * 111320 / 2.6286)  # the week map is north up at zoom 14.15
    station = (4.8995, 52.3772)
    for key, (lon, lat) in {'mon': station, 'tue': (4.8986, 52.3741), 'wed': (4.8826, 52.3760), 'thu': (4.8868, 52.3700), 'fri': station, 'sat': station, 'sun': station}.items():
        x, y = px(lon, lat); r = 150 if key == 'thu' else 95
        dim = week.point(lambda v: int(v * 0.45 + 70))
        mask = Image.new('L', (W, H), 0); ImageDraw.Draw(mask).ellipse((x - r, y - r, x + r, y + r), fill=255)
        out = Image.composite(week, dim, mask.filter(ImageFilter.GaussianBlur(6)))
        ImageDraw.Draw(out).ellipse((x - r, y - r, x + r, y + r), outline='#E23D77', width=7)
        out.crop((130, 0, 1090, 640)).resize((480, 320), Image.LANCZOS).save(ROOT / f'poc/story/loc_{key}.jpg', quality=84)
    print('wrote locators')


def story_cast():
    """Portraits for the story's people, cut from the cast sheet that tools/blender/cutscene/story_cast.py renders."""
    for src, crops in (('poc/story/cast_sheet.jpg', (('cast_greet', (75, 135, 345, 405)), ('cast_henk', (705, 955, 995, 1245)), ('cast_koos', (290, 1425, 565, 1700)),
                                                     ('cast_girl', (640, 1860, 920, 2140)), ('cast_preacher', (1125, 1785, 1405, 2065)))),):
        path = ROOT / src
        if not path.exists():
            print('story cast: missing', src); continue
        im = Image.open(path).convert('RGB')
        for name, box in crops:
            im.crop(box).resize((320, 320), Image.LANCZOS).save(ROOT / f'poc/story/{name}.jpg', quality=88)
            print('wrote', name)


if __name__ == '__main__':
    main()
    story_cast()
    locators()
    colour_script()
