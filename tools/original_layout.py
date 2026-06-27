"""Render textbook pages with their embedded fonts and shared artwork."""
import html
import shutil
from xml.etree import ElementTree as ET
from xml.sax.saxutils import quoteattr

from .editions import ROOT, XHTML
from .pdf.unit_fonts import print_face
from .readers import EPUB

ASSETS = ROOT / 'shared/assets'
FONTS = ROOT / 'shared/fonts'
STYLES = ROOT / 'shared/original-layout'
SVG = 'http://www.w3.org/2000/svg'
ET.register_namespace('', SVG)


def font_styles(reader, language, characters):
    directory = reader / 'fonts'
    directory.mkdir()
    faces = [('Adventor', 'normal', 400, 'texgyreadventor-regular.otf'),
             ('Adventor', 'normal', 700, 'texgyreadventor-bold.otf'),
             ('Heros', 'normal', 400, 'texgyreheros-regular.otf'),
             ('Heros', 'normal', 700, 'texgyreheros-bold.otf'),
             ('Heros', 'italic', 400, 'texgyreheros-italic.otf'),
             ('Heros', 'italic', 700, 'texgyreheros-bolditalic.otf'),
             ('Lateef', 'normal', 400, 'Lateef-Medium.ttf'),
             ('Lateef', 'normal', 700, 'Lateef-Bold.ttf')]
    notices = ['GUST-FONT-LICENSE.txt', 'LPPL-1.3c.txt', 'OFL-Lateef.txt']
    if language == 'zh':
        faces.extend([('Han', 'normal', 400, 'SourceHanSansCN-Regular.otf'),
                      ('Han', 'normal', 700, 'NotoSansCJKSC-Bold.otf')])
        notices.extend(['OFL-Source-Han-Sans.txt', 'OFL-Noto-CJK.txt'])
    def source(name):
        return (FONTS / name) if (FONTS / name).is_file() else (FONTS / 'original-layout' / name)
    css = []
    for family, style, weight, name in faces:
        if name.endswith('.otf'):
            variant = {('normal', 400):'Regular', ('normal', 700):'Bold',
                       ('italic', 400):'Italic', ('italic', 700):'BoldItalic'}[style, weight]
            publication_name = {'Heros':'Text', 'Adventor':'Display', 'Han':'Han'}[family]
            filename = f'UnitPrint{publication_name}-{variant}.ttf'
            print_face(source(name), directory / filename, characters,
                       'Unit Print ' + publication_name, variant)
        else:
            filename = name
            shutil.copyfile(source(name), directory / name)
        css.append(f"@font-face {{font-family:{family};font-style:{style};font-weight:{weight};"
                   f"src:url('fonts/{filename}');}}")
    (reader / 'page.css').write_text('\n'.join(css) + '\n' + (STYLES / 'page.css').read_text())
    return ''.join(f'<h2>{html.escape(name)}</h2><pre>{html.escape(source(name).read_text())}</pre>'
                   for name in notices)


def artwork(picture_title):
    pictures = {}
    office = ET.parse(ASSETS / 'course/036-office.svg').getroot()
    office.set('class', 'office')
    office.set('aria-label', picture_title)
    pictures['office'] = ET.tostring(office, encoding='unicode', short_empty_elements=False)
    symbols = ET.parse(ASSETS / 'section-icons.svg').getroot()
    for symbol in symbols.findall(f'.//{{{SVG}}}symbol'):
        name = symbol.attrib['id']
        icon = ET.Element(f'{{{SVG}}}svg', {'viewBox':symbol.attrib['viewBox'],
                         'class':'icon ' + name, 'aria-hidden':'true'})
        icon.extend(symbol)
        pictures[name] = ET.tostring(icon, encoding='unicode', short_empty_elements=False)
    return pictures


def render_element(node, pictures):
    if node.tag == 'art':
        return pictures[node.attrib['ref']]
    if node.tag.startswith('{' + SVG + '}'):
        return ET.tostring(node, encoding='unicode', short_empty_elements=False).removesuffix(node.tail or '')
    attributes = ''.join(f' {k}={quoteattr(v)}' for k, v in node.attrib.items())
    if node.tag == 'svg':
        attributes = f' xmlns="{SVG}"' + attributes
    if node.tag in ('img', 'br', 'col', 'hr', 'wbr'):
        return f'<{node.tag}{attributes} />'
    content = html.escape(node.text or '')
    for child in node:
        content += render_element(child, pictures) + html.escape(child.tail or '')
    return f'<{node.tag}{attributes}>{content}</{node.tag}>'


def render_page(page, pictures):
    number = int(page.attrib['printed'])
    side = 'recto' if number % 2 else 'verso'
    body = ''.join(render_element(node, pictures) for node in page)
    return f'<section class="leaf {side}" id="page-{number}" aria-label="{number}">{body}</section>'


def document(language, title, content, reader=False):
    body_class = ' class="reader"' if reader else ''
    return (f'<!DOCTYPE html><html xmlns="{XHTML}" xmlns:epub="{EPUB}" lang="{language}" xml:lang="{language}">'
            f'<head><meta charset="utf-8" /><title>{html.escape(title)}</title>'
            '<meta name="viewport" content="width=576,height=960" />'
            '<link rel="stylesheet" href="page.css" /></head>'
            f'<body{body_class}>{content}</body></html>')
