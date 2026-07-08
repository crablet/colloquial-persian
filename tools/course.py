"""Publish the two independent manuscripts on the third edition's original page sequence."""
import copy
import html
import json
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import pymupdf
from playwright.sync_api import sync_playwright

from .editions import ROOT
from .original_layout import artwork, document, font_styles, render_element, render_page
from .pdf.browser import launch_browser
from .pdf.repair_pdf_text import repair
from .pdf.verify_course_text import verify_copy
from .readers import package_epub


def roman(value):
    digits = ((50, 'l'), (40, 'xl'), (10, 'x'), (9, 'ix'), (5, 'v'), (4, 'iv'), (1, 'i'))
    result = ''
    for amount, symbol in digits:
        count, value = divmod(value, amount)
        result += symbol * count
    return result


def page_label(number):
    if number >= 36:
        return str(number - 35)
    if number == 1:
        return 'Cover'
    return roman(number + (2 if number >= 7 else 1))


def page_name(n):
    return f'page-{n:03}'


class Course:
    def __init__(self, language, *, manuscripts=None):
        self.language = language
        directory = ROOT / 'books' / language
        self.meta = json.loads((directory / 'book.json').read_text())
        self.pages = {}
        self.targets = {}
        self.pictures = artwork('两位同事在办公桌前互致问候。' if language == 'zh' else
                                'Two colleagues greet each other across a desk. The clock shows eight.')
        self.assets = {}
        chapters = manuscripts or directory / 'chapters'
        for chapter in self.meta['chapters']:
            first, last = chapter['source_pages']
            key = chapter['id']
            self.targets[key] = first
            if key == 'unit-01':
                master = directory / 'original-layout/unit-01.xml'
                if manuscripts is None:
                    include = ET.parse(chapters / 'unit-01.html').find('include')
                    if include is None or (chapters / include.get('src', '')).resolve() != master:
                        raise ValueError('The first unit must use the approved typesetting master')
                root = ET.parse(master).getroot()
            else:
                root = ET.parse(chapters / (key + '.html')).getroot()
            for n, section in zip(range(first, last + 1), root, strict=True):
                sample = key == 'unit-01'
                if int(section.get('scan' if sample else 'data-source-page', '0')) != n:
                    raise ValueError(f'Incorrect source-page reference in {key}: {n}')
                self.pages[n] = (section, sample)
                for el in section.iter():
                    if ident := el.get('id'):
                        if ident in self.targets and self.targets[ident] != n:
                            raise ValueError(f'Duplicate target {ident} on pages {self.targets[ident]} and {n}')
                        self.targets[ident] = n
                    if el.tag == 'img':
                        href = el.attrib['src']
                        if not re.fullmatch(r'assets/[a-zA-Z0-9_.-]+', href):
                            raise ValueError(f'Unexpected image path {href}')
                        name = Path(href).name
                        path = ROOT / 'shared/assets/course' / name
                        if not path.is_file():
                            raise ValueError(f'Missing illustration {href}')
                        self.assets[href] = path
                self.targets[f'source-{n:04}'] = n
                if sample:
                    self.targets[f'page-{n-35}'] = n
        if sorted(self.pages) != list(range(1, 490)):
            raise ValueError('The complete third edition has 489 physical pages')
        for n, (section, _) in self.pages.items():
            for link in section.iter('a'):
                ref = link.get('href', '')
                if ref.startswith('#') and ref[1:] not in self.targets:
                    raise ValueError(f'Unresolved link on page {n}: {ref}')

    def body(self, n, *, separate=False):
        section, sample = self.pages[n]
        section = copy.deepcopy(section)
        if sample:
            for heading in section.iter():
                ident = heading.get('id', '')
                exercise = re.fullmatch(r'p\d+-exercise-(\d+)', ident)
                if exercise:
                    target = 'answers-unit-01-exercise-' + exercise[1]
                elif ident == 'p8-comprehension-title':
                    target = 'answers-unit-01-comprehension'
                else:
                    continue
                label = heading.find('span')
                if label is not None and target in self.targets:
                    anchor = ET.Element('a', {'href':'#' + target, 'class':'sample-answer'})
                    anchor.text, label.text = label.text, None
                    anchor.extend(list(label))
                    label[:] = [anchor]
        for el in section.iter('a'):
            ref = el.get('href', '')
            if ref.startswith('#'):
                target = self.targets[ref[1:]]
                ident = self.anchor(ref[1:], target)
                prefix = page_name(target) + '.xhtml' if separate else ''
                el.set('href', prefix + '#' + ident)
        return render_page(section, self.pictures) if sample else render_element(section, self.pictures)

    def anchor(self, ident, n):
        if self.pages[n][1] and (ident.startswith('source-') or ident == 'unit-01'):
            return f'page-{n-35}'
        if any(c['id'] == ident for c in self.meta['chapters']):
            return f'source-{n:04}'
        return ident

    def prepare(self, reader):
        reader.mkdir()
        chars = ''.join(''.join(p.itertext()) for p, _ in self.pages.values())
        notices = font_styles(reader, self.language, chars + self.meta['title'] + '0123456789字体许可目录Font licences')
        with (reader / 'page.css').open('a') as stream:
            stream.write('\n' + (ROOT / 'shared/original-layout/course.css').read_text())
        for href, path in self.assets.items():
            dest = reader / href
            dest.parent.mkdir(exist_ok=True)
            shutil.copyfile(path, dest)
        (reader / 'font-licenses.xhtml').write_text(document(self.meta['language'], 'Font licences', notices))

    def navigation(self):
        toc = []
        for chapter in self.meta['chapters']:
            number = chapter['source_pages'][0]
            toc.append(f'<li><a href="{page_name(number)}.xhtml">{html.escape(chapter["title"])}</a></li>')
        pages = ''.join(f'<li><a href="{page_name(n)}.xhtml">{page_label(n)}</a></li>' for n in self.pages)
        contents = '目录' if self.language == 'zh' else 'Contents'
        licences = '字体许可' if self.language == 'zh' else 'Font licences'
        return (f'<h1>{html.escape(self.meta["title"])}</h1><nav epub:type="toc"><h2>{contents}</h2>'
                f'<ol>{"".join(toc)}</ol></nav><nav epub:type="page-list"><ol>{pages}</ol></nav>'
                f'<p><a href="font-licenses.xhtml">{licences}</a></p>')


# Print continuous Persian words as one shaped text run. Straight underline strokes
# retain emphasis without splitting copied words at a styled syllable.
PRINT_STRESS = """() => {
  const context=document.createElement('canvas').getContext('2d');
  for (const leaf of document.querySelectorAll('.course-page')) {
    const frame=leaf.getBoundingClientRect(), marks=[];
    for (const run of leaf.querySelectorAll('[lang="fa"]')) {
      const children=[...run.children];
      if (!children.length || !children.every(e=>e.tagName==='U' && !e.children.length)) continue;
      for (const u of children) {
        const range=document.createRange();range.selectNodeContents(u);
        const css=getComputedStyle(u);context.font=css.font;
        const ascent=context.measureText('ی').fontBoundingBoxAscent;
        for (const r of range.getClientRects()){
          if (r.width<=0) continue;
          marks.push([r.left-frame.left,Math.round(r.top-frame.top+ascent+parseFloat(css.textUnderlineOffset)),
            r.width,Math.max(1,Math.round(parseFloat(css.textDecorationThickness)))]);
        }
      }
      run.textContent=run.textContent;
    }
    for (const [x,y,w,h] of marks){
      const stroke=document.createElement('span');
      stroke.setAttribute('aria-hidden','true');
      Object.assign(stroke.style,{position:'absolute',left:x+'px',top:y+'px',width:w+'px',height:h+'px',backgroundColor:'#151515'});
      leaf.append(stroke);
    }
  }
}"""


MEASURE = """() => {
  const unit = .75;
  const pages = [...document.querySelectorAll('section.leaf')];
  const results = [], links = [], targets = {}, rotated = {};
  for (let i=0; i<pages.length; i++) {
    const page=pages[i], frame=page.getBoundingClientRect(), body=page.querySelector('.page-body');
    const rect=body.getBoundingClientRect();
    const overflow=[];
    const outOfPage=[];
    if (i>0){
      const walker=document.createTreeWalker(page,NodeFilter.SHOW_TEXT);
      while (walker.nextNode()) {
        const node=walker.currentNode;
        if (!node.textContent.trim() || node.parentElement.closest('svg')) continue;
        const range=document.createRange();range.selectNodeContents(node);
        for(const r of range.getClientRects()){
          if(r.width && (r.left<frame.left-1 || r.right>frame.right+1 || r.top<frame.top-1 || r.bottom>frame.bottom+1)){
            outOfPage.push(node.textContent.slice(0,65));break;
          }
        }
      }
    }
    const labels=page.querySelectorAll('.sign-drawing .vertical, .fish-stamp .stamp-face > span');
    if (labels.length) {
      rotated[i]=Array.from(labels, label=>{
        const r=label.getBoundingClientRect();
        return [(r.left-frame.left)*unit,(r.top-frame.top)*unit,(r.right-frame.left)*unit,(r.bottom-frame.top)*unit];
      });
    }
    for (const cell of page.querySelectorAll('td,.lex-definition,.lex-script,.speech')) {
      if (cell.scrollWidth > cell.clientWidth+2) overflow.push(cell.textContent.slice(0,70));
    }
    for (const el of [page, ...page.querySelectorAll('[id]')]) {
      if (el.id) targets[el.id]=[i,(el.getBoundingClientRect().top-frame.top)*unit];
    }
    for (const a of page.querySelectorAll('a[href^="#"]')) {
      for (const r of a.getClientRects()) if(r.width>0 && r.height>0) {
        links.push([i,a.getAttribute('href').slice(1),[(r.left-frame.left)*unit,(r.top-frame.top)*unit,
          (r.right-frame.left)*unit,(r.bottom-frame.top)*unit]]);
      }
    }
    const missing=[...page.querySelectorAll('img')].filter(im=>!im.complete || !im.naturalWidth);
    results.push({page:i+1,bottom:(rect.bottom-frame.top)*unit,overflow,outOfPage,missing:missing.length});
  }
  return {results,links,targets,rotated,failedFonts:[...document.fonts].filter(f=>f.status==='error').map(f=>f.family)};
}"""


def export_pdf(course, work, reader, target):
    combined = reader / 'print.html'
    combined.write_text(document(course.meta['language'], course.meta['title'],
                                 ''.join(course.body(n) for n in course.pages), reader=True))
    raw = work / 'raw.pdf'
    with sync_playwright() as pw, launch_browser(pw) as browser:
        page = browser.new_page(viewport={'width': 576, 'height': 960}, device_scale_factor=1)
        page.emulate_media(media='print')
        page.goto(combined.as_uri(), timeout=180000)
        page.evaluate('document.fonts.ready')
        page.evaluate(PRINT_STRESS)
        layout = page.evaluate(MEASURE)
        problems = [r for r in layout['results'] if r['page'] != 1 and
                    (r['bottom'] > 699 or r['overflow'] or r['outOfPage'] or r['missing'])]
        if problems or layout['failedFonts']:
            raise ValueError(f'Page overflow, illustration or font failure: {problems[:8]}, {layout["failedFonts"]}')
        page.pdf(path=raw, print_background=True, prefer_css_page_size=True, tagged=True)
    combined.unlink()
    searchable = work / 'searchable.pdf'
    repair(raw, searchable, font_family='Lateef', include_forms=True)
    with pymupdf.open(searchable) as book, pymupdf.open(raw) as original:
        if len(book) != len(course.pages):
            raise ValueError(f'{len(book)} PDF pages for {len(course.pages)} source pages')
        for n, page in enumerate(book):
            for link in page.get_links():
                if link['kind'] != pymupdf.LINK_URI:
                    page.delete_link(link)
            if page.rect != pymupdf.Rect(0, 0, 432, 720):
                raise ValueError(f'Unexpected size on page {n+1}')
            if n:
                label_boxes = [pymupdf.Rect(box) + (-3, -3, 3, 3)
                               for box in layout['rotated'].get(str(n), [])]
                for span in page.get_texttrace():
                    if abs(span['dir'][1]) > .0001 and not any(box.contains(span['bbox']) for box in label_boxes):
                        raise ValueError(f'Tilted typesetting on page {n+1}')
            if page.get_pixmap(colorspace=pymupdf.csGRAY).samples != original[n].get_pixmap(colorspace=pymupdf.csGRAY).samples:
                raise ValueError(f'Unicode binding changed the ink on page {n+1}')
        for p, ident, coords in layout['links']:
            n = course.targets[ident]
            destination = course.anchor(ident, n)
            dest, top = layout['targets'].get(destination, (n-1, 0))
            box = pymupdf.Rect(coords) & book[p].rect
            if not box.is_empty:
                book[p].insert_link({'kind':pymupdf.LINK_GOTO,'from':box,'page':dest,
                                     'to':pymupdf.Point(0,max(0,top-8)),'zoom':0})
        book.set_toc([[1, c['title'], c['source_pages'][0]] for c in course.meta['chapters']])
        book.set_page_labels([{'startpage':0,'prefix':'Cover'},{'startpage':1,'style':'r','firstpagenum':3},
                              {'startpage':6,'style':'r','firstpagenum':9},{'startpage':35,'style':'D','firstpagenum':1}])
        book.set_metadata({'title':course.meta['title'],'author':course.meta['author'],
                           'subject':'Colloquial Persian · Third edition, 2011'})
        book.xref_set_key(book.pdf_catalog(),'Lang','('+course.meta['language']+')')
        book.save(target, garbage=2, deflate=True)
    verify_copy(course, work, target)


def build_course(language, work, formats):
    course = Course(language)
    reader = work / 'reader'
    course.prepare(reader)
    files = {}
    stem = f'colloquial-persian-{language}'
    if formats in ('pdf', 'all'):
        pdf = work / (stem + '.pdf')
        export_pdf(course, work, reader, pdf)
        files[pdf.name] = pdf
    if formats in ('epub', 'html', 'all'):
        for n in course.pages:
            (reader / (page_name(n) + '.xhtml')).write_text(document(
                course.meta['language'], course.meta['title'] + ' · ' + page_label(n), course.body(n, separate=True)))
        (reader / 'toc.xhtml').write_text(document(course.meta['language'],course.meta['title'],course.navigation()))
        if formats in ('epub','all'):
            epub=work/(stem+'.epub')
            package_epub(course.meta,[page_name(n) for n in course.pages],reader,epub,fixed_layout=True)
            files[epub.name]=epub
        if formats in ('html','all'):
            (reader / 'index.html').write_text(document(course.meta['language'],course.meta['title'],
                ''.join(course.body(n) for n in course.pages),reader=True))
            (reader / '.generated-reader').write_text(language+'\n')
            files[language]=reader
    return files
