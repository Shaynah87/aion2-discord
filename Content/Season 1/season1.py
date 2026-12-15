"""Season-Roadmap: native Discord-Texte, Monatsbanner und Albtraum-Diagramm."""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps


def font(size, bold=False):
    name = 'DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'
    return ImageFont.truetype(name, size)


def background(folder, filename, size):
    # Die gesamte Vorlage erhalten, einschließlich Rahmen und Ornamenten.
    with Image.open(folder.parent / filename) as source:
        return source.convert('RGB').resize(size, Image.Resampling.LANCZOS)


def season_banner(folder, data, now):
    from datetime import datetime
    from PIL import ImageFilter
    path = folder / 'season_header.png'
    with Image.open(folder.parent / 'season_banner.png') as source:
        im = ImageOps.fit(source.convert('RGB'), (1200, 220), Image.Resampling.LANCZOS).convert('RGBA')
    d = ImageDraw.Draw(im)
    title = data['title'].upper()
    period = data['period']
    start, end = (datetime.strptime(x.strip(), '%d.%m.%Y').date() for x in period.split('–'))
    if now.date() < start:
        status, color = 'KOMMEND', '#E9A34B'
    elif now.date() >= end:
        status, color = 'BEENDET', '#A0A0A0'
    else:
        status, color = 'LAUFEND', '#75C987'
    tf, sf = font(49, True), font(31, True)
    spacing, gap = 2, 18
    tb = d.textbbox((0, 0), title, font=tf)
    prefix = period + ' · '
    subtitle = prefix + status
    sb = d.textbbox((0, 0), subtitle, font=sf)
    th, sh = tb[3]-tb[1], sb[3]-sb[1]
    top = round((220-th-gap-sh)/2)
    width = sum(d.textlength(c, font=tf) for c in title) + spacing*(len(title)-1)
    x = (1200-width)/2
    mask = Image.new('L', im.size)
    md = ImageDraw.Draw(mask)
    for c in title:
        md.text((x, top-tb[1]), c, font=tf, fill=255)
        x += d.textlength(c, font=tf)+spacing
    x = (1200-d.textlength(subtitle, font=sf))/2
    y = top+th+gap-sb[1]
    shadow = Image.new('RGBA', im.size)
    sd = ImageDraw.Draw(shadow)
    sd.text((x+1,y+2), subtitle, font=sf, fill=(0,0,0,210), stroke_width=2)
    title_shadow = Image.new('RGBA', im.size)
    title_shadow.paste((0,0,0,210), (2,3,1202,223), mask)
    im = Image.alpha_composite(im, title_shadow.filter(ImageFilter.GaussianBlur(2.5)))
    im = Image.alpha_composite(im, shadow.filter(ImageFilter.GaussianBlur(2)))
    outline = mask.filter(ImageFilter.MaxFilter(3))
    im.paste((18,22,29,255), (0,0), outline)
    gradient = Image.new('RGBA', im.size)
    gd = ImageDraw.Draw(gradient)
    for yy in range(top, top+th+1):
        t = (yy-top)/max(1,th)
        rgb = tuple(round(a+(b-a)*t) for a,b in zip((249,249,246),(167,172,179)))
        gd.line((0,yy,1200,yy), fill=rgb+(255,))
    im.paste(gradient, (0,0), mask)
    d = ImageDraw.Draw(im)
    d.text((x,y), prefix, font=sf, fill='#d9d9d5', stroke_width=1, stroke_fill='#171c23')
    d.text((x+d.textlength(prefix,font=sf),y), status, font=sf, fill=color, stroke_width=1, stroke_fill='#171c23')
    im.convert('RGB').save(path)
    return path


def banner(folder, title, index):
    path = folder / f'month_{index:02}_banner.png'
    im = Image.new('RGB', (1200, 100), '#292b2f')
    d = ImageDraw.Draw(im)
    d.text((600, 50), title, font=font(39, True), fill='#f2f3f5', anchor='mm')
    im.save(path)
    return path


def nightmare(folder):
    path = folder / 'albtraum.png'
    im = Image.new('RGBA', (1200, 380), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for x, y, end in [(360, 48, 94), (360, 140, 94), (360, 240, 286), (360, 332, 286)]:
        d.line([(x,y),(400,y),(400,end),(440,end)], fill='#92959d', width=3)
    for y in (94,286):
        d.line([(760,y),(800,y),(800,190),(840,190)], fill='#92959d', width=3)
    def node(x,y,w,label,bg,fg):
        d.rounded_rectangle((x,y-34,x+w,y+34), radius=9, fill=bg)
        d.text((x+w/2,y),label,font=font(27,True),fill=fg,anchor='mm')
    for y,label in zip((48,140,240,332),('Torwächter Pinopi','Rasender Feruk','Fafnirs Giftblut','Geist Giselle')):
        node(10,y,350,label,'#33353c','#eeeeee')
    node(440,94,320,'Festenhüter Notun','#24382d','#75C987')
    node(440,286,320,'Mutierter Gerod','#24382d','#75C987')
    node(840,190,350,'Zikels Schemen','#23394e','#78b5ed')
    im.save(path)
    return path


def release_label(release, now):
    from datetime import datetime
    date = datetime.fromisoformat(release['date']).date()
    released = release.get('released', False)
    release_at = release.get('release_at')
    if release_at:
        target = datetime.fromisoformat(release_at)
        if target.tzinfo is None:
            target = target.replace(tzinfo=now.tzinfo)
        released = released or now >= target
    else:
        released = released or now.date() > date
    return f"{date:%d.%m.%Y}", released


def date_strip(release, now):
    date, released = release_label(release, now)
    im = Image.new('RGBA', (1200, 52), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = font(31, True)
    suffix = '' if released else ' · KOMMEND'
    width = d.textlength(date + suffix, font=f)
    left = (1200 - width) / 2
    right = left + width
    d.line((0, 26, left-24, 26), fill='#45474c', width=2)
    d.line((right+24, 26, 1199, 26), fill='#45474c', width=2)
    d.text((left, 26), date, font=f, fill='#b5bac1', anchor='lm')
    if suffix:
        d.text((left+d.textlength(date, font=f), 26), suffix, font=f,
               fill='#E9A34B', anchor='lm')
    return im


def month_with_date(folder, title, index, release, now):
    # Erstes Datum und Monatsbanner in einem Anhang: spart Discord-Anhänge.
    path = folder / f'month_{index:02}_banner.png'
    with Image.open(banner(folder, title, index)) as base:
        month = base.convert('RGBA')
    im = Image.new('RGBA', (1200, 164), (0, 0, 0, 0))
    im.paste(month, (0, 0))
    im.alpha_composite(date_strip(release, now), (0, 112))
    im.save(path)
    return path


def date_banner(folder, release, now, prefix):
    path = folder / f'{prefix}_date.png'
    date_strip(release, now).save(path)
    return path


def render(folder, now):
    data = json.loads((folder / 'season1_data.json').read_text(encoding='utf-8'))
    yield 'season_header', {'content': ''}, [season_banner(folder, data, now)]
    if data.get('translation_note'):
        yield 'translation_note', {'content': '*' + data['translation_note'] + '*'}, []
    for i, month in enumerate(data['months'], 1):
        releases = []
        for release in sorted(month['releases'], key=lambda r: r['date']):
            sections = [(name, lines) for name, lines in release['sections']
                        if name != 'Weitere Inhalte' and lines]
            if sections:
                releases.append((release, sections))
        if not releases:
            continue
        prefix = f'month_{i:02}'
        yield prefix + '_banner', {'content': ''}, [month_with_date(folder, month['title'], i, releases[0][0], now)]
        for j, (release, sections) in enumerate(releases, 1):
            patch = f'{prefix}_release_{j:02}'
            if j > 1:
                yield patch + '_date', {'content': ''}, [date_banner(folder, release, now, patch)]
            blocks = []
            part = 0

            def flush():
                nonlocal part
                if blocks:
                    part += 1
                    body = '\n'.join(blocks)
                    blocks.clear()
                    return (f'{patch}_part_{part:02}', {'content': body}, [])

            for name, lines in sections:
                quoted = []
                for line in lines:
                    if line.startswith(('**', '*Wöchentlicher', '★')) or name == 'Albtraum':
                        quoted.append('> ' + line)
                    else:
                        quoted.append('> • ' + line)
                block = f'## {name}\n' + '\n'.join(quoted)
                if len(block) > 1900:
                    raise ValueError(f'Abschnitt zu lang: {name}')
                if len('\n'.join(blocks + [block])) > 1900:
                    yield flush()
                blocks.append(block)
                if name == 'Albtraum':
                    yield flush()
                    yield patch + '_albtraum', {'content': ''}, [nightmare(folder)]
            if blocks:
                yield flush()
    if data.get('release_note'):
        yield 'release_note', {'content': '*' + data['release_note'] + '*'}, []
