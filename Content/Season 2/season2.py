"""Season-Roadmap: native Discord-Texte, Monatsbanner und Release-Status."""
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


def season_started(data, now):
    """Saisonstart beim Content-Wechsel um 09:00 Uhr deutscher Zeit."""
    from datetime import datetime, time
    from zoneinfo import ZoneInfo
    tz = ZoneInfo('Europe/Berlin')
    local = now.replace(tzinfo=tz) if now.tzinfo is None else now.astimezone(tz)
    start = datetime.strptime(data['period'].split('–')[0].strip(), '%d.%m.%Y').date()
    return local >= datetime.combine(start, time(9, 0), tzinfo=tz)


def season_banner(folder, data, now):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from PIL import ImageFilter
    path = folder / 'season_header.png'
    with Image.open(folder.parent / 'season_banner.png') as source:
        im = ImageOps.fit(source.convert('RGB'), (1200, 220), Image.Resampling.LANCZOS).convert('RGBA')
    d = ImageDraw.Draw(im)
    title = data['title'].upper()
    period = data['period']
    start, end = (datetime.strptime(x.strip(), '%d.%m.%Y').date() for x in period.split('–'))
    tz = ZoneInfo('Europe/Berlin')
    local = now.replace(tzinfo=tz) if now.tzinfo is None else now.astimezone(tz)
    if not season_started(data, now):
        status, color = 'KOMMEND', '#E9A34B'
    elif local.date() >= end:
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


def banner(folder, title, index, coming=False):
    path = folder / f'month_{index:02}_banner.png'
    # Gleiche Monatsbanner-Optik, bei kommenden Monaten mit zweiter Zeile.
    height = 140 if coming else 100
    im = Image.new('RGB', (1200, height), '#292b2f')
    d = ImageDraw.Draw(im)
    d.text((600, 46 if coming else 50), title, font=font(39, True), fill='#f2f3f5', anchor='mm')
    if coming:
        f = font(27, True)
        label = 'Kommend'
        d.text((600, 99), label, font=f, fill='#d9d9d5', anchor='mm')
        half = d.textlength(label, font=f) / 2
        for x in (600-half-28, 600+half+28):
            d.polygon([(x, 91), (x+8, 99), (x, 107), (x-8, 99)], fill='#E9A34B')
    im.save(path)
    return path


def nightmare(folder, bosses):
    """Traumebene II: Season-1-Layout mit den deutschen Bossnamen aus dem Spiel."""
    path = folder / 'albtraum.png'
    im = Image.new('RGBA', (1200, 380), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for x, y, end in [(360, 48, 94), (360, 140, 94), (360, 240, 286), (360, 332, 286)]:
        d.line([(x,y),(400,y),(400,end),(440,end)], fill='#92959d', width=3)
    for y in (94,286):
        d.line([(760,y),(800,y),(800,190),(840,190)], fill='#92959d', width=3)
    def node(x,y,w,label,bg,fg):
        d.rounded_rectangle((x,y-34,x+w,y+34), radius=9, fill=bg)
        size = 27
        while d.textlength(label, font=font(size,True)) > w-20 and size > 14:
            size -= 1
        d.text((x+w/2,y),label,font=font(size,True),fill=fg,anchor='mm')
    for y,label in zip((48,140,240,332),bosses['entry']):
        node(10,y,350,label,'#33353c','#eeeeee')
    for y,label in zip((94,286),bosses['middle']):
        node(440,y,320,label,'#24382d','#75C987')
    node(840,190,350,bosses['final'],'#23394e','#78b5ed')
    im.save(path)
    return path


def release_status(line, now):
    """Return (release date, released). Plain text and info have no release status."""
    if isinstance(line, str) or line.get('kind') == 'info':
        return None, True
    from datetime import date, datetime, time
    from zoneinfo import ZoneInfo
    tz = ZoneInfo('Europe/Berlin')
    local = now.replace(tzinfo=tz) if now.tzinfo is None else now.astimezone(tz)
    day = date.fromisoformat(line['date']) if line.get('date') else None
    target = None
    if line.get('release_at'):
        target = datetime.fromisoformat(line['release_at'])
        target = target.replace(tzinfo=tz) if target.tzinfo is None else target.astimezone(tz)
        if day is None:
            day = target.date()
    elif day:
        target = datetime.combine(day, time(9, 0), tzinfo=tz)
    released = bool(line.get('released', False)) or (
        line.get('auto_release', True) and target is not None and local >= target
    )
    return day, released


def format_line(line, now):
    if isinstance(line, str):
        return line
    if line.get('kind') == 'info':
        return line['text']
    day, released = release_status(line, now)
    result = line['text']
    if day and line.get('show_date', True):
        result += f' *({day:%d.%m.%Y})*' if released else f' ({day:%d.%m.%Y})'
    return result


def quote_line(line, name, now):
    text = format_line(line, now)
    if not text:
        return ['> ']
    plain = (isinstance(line, dict) and (line.get('bullet') is False or line.get('kind') == 'info'))
    prefix = '> ' if plain or text.startswith(('**', '*', '★')) or name == 'Albtraum' else '> • '
    result = [prefix + text]
    if isinstance(line, dict):
        result.extend('> *' + note + '*' for note in line.get('notes', []))
    return result


def quote_section(lines, name, now, show_coming):
    """Group upcoming entries once per category, keeping their notes with them."""
    if not show_coming:
        return [q for line in lines for q in quote_line(line, name, now)]
    groups = []
    heading, entries = None, []
    for line in lines:
        if isinstance(line, str) and not line.strip():
            continue
        if isinstance(line, str) and line.startswith('**') and line.endswith('**'):
            if heading is not None or entries:
                groups.append((heading, entries))
            heading, entries = line, []
        elif ((isinstance(line, dict) and line.get('kind') == 'info') or
              (isinstance(line, str) and line.startswith('*') and not line.startswith('**'))):
            if entries:
                entries[-1][1].append(line)
            else:
                entries.append([line, []])
        else:
            entries.append([line, []])
    if heading is not None or entries:
        groups.append((heading, entries))

    def render_groups(want_released, keep_headings=True):
        output = []
        for title, items in groups:
            selected = [(entry, details) for entry, details in items
                        if release_status(entry, now)[1] == want_released]
            if not selected:
                continue
            if output:
                output.append('> ')
            if title and keep_headings:
                output.extend(quote_line(title, name, now))
            for entry, details in selected:
                output.extend(quote_line(entry, name, now))
                for detail in details:
                    output.extend(quote_line(detail, name, now))
        return output

    # A single shared subheading (e.g. Eroberung) stays above both groups.
    shared = len(groups) == 1 and groups[0][0] is not None
    available = render_groups(True, not shared)
    coming = render_groups(False, not shared)
    if not coming:
        return [q for line in lines for q in quote_line(line, name, now)]
    output = quote_line(groups[0][0], name, now) if shared else []
    output.extend(available)
    if available:
        output.append('> ')
    output.append('> **🔸 Kommend 🔸**')
    output.extend(coming)
    return output


def month_started(month, data, now):
    """Erster freigegebener Inhalt mit Termin im betreffenden Monat.

    Auch Ergänzungen in früheren Kategorien zählen; Hinweise nicht.
    Bei unbestätigten Terminen wird nicht automatisch freigegeben.
    """
    names = ('JANUAR', 'FEBRUAR', 'MÄRZ', 'APRIL', 'MAI', 'JUNI',
             'JULI', 'AUGUST', 'SEPTEMBER', 'OKTOBER', 'NOVEMBER', 'DEZEMBER')
    name, year = month['title'].strip().upper().rsplit(' ', 1)
    target_month = (int(year), names.index(name) + 1)
    for group in data['months']:
        for section_name, lines in group['sections']:
            if section_name == 'Weitere Inhalte':
                continue
            for line in lines:
                if not isinstance(line, dict) or line.get('kind') == 'info':
                    continue
                day, released = release_status(line, now)
                if day and (day.year, day.month) == target_month and released:
                    return True
    return False


def render(folder, now):
    data = json.loads((folder / 'season2_data.json').read_text(encoding='utf-8'))
    if data.get('layout_revision') != 7:
        raise ValueError('Season 2: falsche JSON-Version. Bitte season2.py und season2_data.json gemeinsam aktualisieren (Layout v7).')
    show_coming = season_started(data, now)
    print(f"Season 2 Layout v7: Kommend-Gruppierung {'aktiv' if show_coming else 'ausgeblendet'}", flush=True)
    yield 'season_header', {'content': ''}, [season_banner(folder, data, now)]
    if data.get('translation_note'):
        yield 'translation_note', {'content': '*' + data['translation_note'] + '*'}, []
    for i, month in enumerate(data['months'], 1):
        sections = [(name, lines) for name, lines in month['sections'] if name != 'Weitere Inhalte' and lines]
        if not sections:
            continue
        prefix = f'month_{i:02}'
        # Ein gemeinsamer Status im Monatsbanner bis zum ersten Release.
        month_coming = show_coming and not month_started(month, data, now)
        yield prefix + '_banner', {'content': ''}, [banner(folder, month['title'], i, coming=month_coming)]
        section_coming = show_coming and not month_coming
        blocks = []
        part = 0
        def flush():
            nonlocal part
            if blocks:
                part += 1
                body = '\n'.join(blocks)
                blocks.clear()
                return (f'{prefix}_part_{part:02}', {'content': body}, [])
        for name, lines in sections:
            is_subsection = name == 'Expedition – Schwer' and i == 1
            quoted = quote_section(lines, name, now, section_coming)
            if is_subsection and blocks:
                blocks[-1] += '\n> \n> **Schwer**\n' + '\n'.join(quoted)
                continue
            heading = f'## {name}'
            block = heading + '\n' + '\n'.join(quoted)
            if len(block) > 1900:
                raise ValueError(f'Abschnitt zu lang: {name}')
            if len('\n'.join(blocks + [block])) > 1900:
                yield flush()
            blocks.append(block)
            if name == 'Albtraum' and month.get('nightmare'):
                yield flush()
                yield prefix + '_albtraum', {'content': ''}, [nightmare(folder, month['nightmare'])]
        if blocks:
            yield flush()

    if data.get('release_note'):
        yield 'release_note', {'content': '*' + data['release_note'] + '*'}, []
