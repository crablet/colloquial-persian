"""Check the text exposed by PDF.js against each separate source leaf."""
import json
import shutil
import subprocess
import sys
import unicodedata
from collections import Counter
from pathlib import Path

from ..editions import ROOT


def compact(value):
    return ''.join(c for c in unicodedata.normalize('NFKC', value)
                   if not c.isspace() and c not in '\u2060\u200e\u200f\u202a\u202b\u202c')


def letters(value):
    return Counter(c for c in compact(value).casefold() if unicodedata.category(c)[0] in 'LMN')


def first_unit_text(node):
    text = node.text or ''
    if node.get('class') == 'speaker' and node.get('dir') == 'rtl':
        text = text[::-1]
    return text + ''.join(first_unit_text(child) + (child.tail or '') for child in node)


def check_extraction(course, extracted):
    totals = Counter()
    for (number, (source, sample)), items in zip(course.pages.items(), extracted, strict=True):
        text = ''.join(item.get('str', '') for item in items)
        if '\ufffd' in text or '\x00' in text:
            raise ValueError(f'Unmapped PDF character on page {number}')
        missing = letters(''.join(source.itertext())) - letters(text)
        if missing:
            raise ValueError(f'Source characters missing from PDF page {number}: {dict(missing)}')
        copied = compact(text)
        if sample and compact(first_unit_text(source)) != copied:
            raise ValueError(f'The accepted first unit has changed reading order on page {number}')
        for run in source.iter():
            language = run.get('lang')
            if language not in ('fa', 'fa-Latn'):
                continue
            if any(child.tag in ('li', 'tr', 'table', 'p') or child.get('lang', language) != language
                   for child in run):
                continue
            expected = compact(''.join(run.itertext()))
            if expected:
                if expected not in copied:
                    raise ValueError(f'Incorrect {language} copy order on page {number}: {expected!r}')
                totals[language] += 1
    return dict(totals)


def verify_copy(course, work: Path, pdf: Path):
    directory = work / 'qa'
    directory.mkdir(exist_ok=True)
    shutil.copytree(ROOT / 'vendor/pdfjs', directory / 'pdfjs', dirs_exist_ok=True)
    report = directory / 'reader-text.json'
    subprocess.run([sys.executable, str(ROOT / 'tools/pdf/check_pdfjs.py'), str(pdf),
                    '--report', str(report)], cwd=work, check=True)
    totals = check_extraction(course, json.loads(report.read_text()))
    print(f"{course.language}: {len(course.pages)} pages, {totals['fa']} Persian runs, "
          f"{totals['fa-Latn']} romanized runs", flush=True)
