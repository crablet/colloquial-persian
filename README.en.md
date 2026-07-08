# Colloquial Persian

[简体中文](README.md) · **English**

Abdi Rafiee’s course for beginners introduces everyday Tehran Persian in 17 units, from greeting a colleague with **سلام** (*salām*, hello) to asking directions and ordering a meal. Both ebooks follow Routledge’s 2011 third edition and include Persian script and romanization. Choose English or Simplified Chinese for the explanations.

## Read or download

| Language | Latest downloads |
| --- | --- |
| English | [PDF][en-pdf] · [EPUB][en-epub] · [Offline HTML (ZIP)][en-html] |
| 简体中文 | [PDF][zh-pdf] · [EPUB][zh-epub] · [Offline HTML (ZIP)][zh-html] |

Use the PDF for reading or printing, or the fixed-layout EPUB in an ebook reader. To read offline in a browser, extract the ZIP and open `index.html`. [Browse all releases](../../releases)

<p align="center">
  <a href="docs/images/unit-01-en-p02.png"><img src="docs/images/unit-01-en-p02.png" width="49%" alt="English edition, page 2. A dialogue and vocabulary for greeting someone and saying goodbye."></a>
  <a href="docs/images/unit-01-en-p03.png"><img src="docs/images/unit-01-en-p03.png" width="49%" alt="English edition, page 3. How to say good morning, with a matching exercise."></a>
</p>

## About this edition

Each ebook has 489 pages and follows the page sequence of *Colloquial Persian: The Complete Course for Beginners*. You can search and copy the Persian and its romanization. Page references in the contents and index take you straight to the relevant passage.

The Chinese edition draws on the existing translation. The English text was assembled from the third-edition scan and earlier transcriptions. The editorial notes document eight readings, including differences between exercises and their answers. The English edition uses the third-edition plates for the street map (page 136), weather map (page 214), and currency (page 226). The cartoons and remaining diagrams were redrawn. The cover background and five photographic scenes were generated from the original compositions. The photo credits identify the original photographers. [Editorial notes (Chinese)](books/zh/editorial-notes.json) · [Page-by-page records (Chinese)](books/zh/page-reviews.json)

## Help improve the book

If you spot a typo, a romanization error or a layout problem, open an issue with the edition language, unit or print page, the passage in question and your suggested correction. You can also send a pull request against either manuscript. [Report an error](../../issues) · [English manuscript](books/en/chapters/) · [Chinese manuscript](books/zh/chapters/)

<details>
<summary>Edit and build the ebooks locally</summary>

Each edition has a `book.json` file for chapter order. Unit 1 has its own XML manuscript. The other chapters are organized by source page. When editing, preserve page references, link targets, Persian half-spaces and stress underlining in the romanization. [English metadata](books/en/book.json) · [Chinese metadata](books/zh/book.json) · [English Unit 1](books/en/original-layout/unit-01.xml) · [Chinese Unit 1](books/zh/original-layout/unit-01.xml)

From the repository root, install the dependencies with Python 3.11 or later.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

PDF export uses Chrome or Chromium. Set `PERSIAN_BOOK_CHROME` to select a browser executable, or use `python -m playwright install chromium` to install Chromium. Build each edition with the following commands.

```sh
python build.py en
python build.py zh
```

Outputs go to `dist/`. The offline readers open at `dist/en/index.html` and `dist/zh/index.html`. Select a single format with `--format pdf`, `--format epub` or `--format html`, or use `--output-dir` to choose a different directory.

</details>

## Rights and licenses

The repository includes the GNU AGPL v3 license. Distribution of the textbook, translations, recordings and publisher’s marks is subject to the permissions granted by their respective rights holders. The fonts and PDF.js carry their own licenses. [Project license](LICENSE) · [Original copyright page](books/en/chapters/copyright.html) · [Font licenses](shared/fonts/) · [PDF.js license](vendor/pdfjs/LICENSE)

[en-pdf]: ../../releases/latest/download/colloquial-persian-en.pdf
[zh-pdf]: ../../releases/latest/download/colloquial-persian-zh.pdf
[en-epub]: ../../releases/latest/download/colloquial-persian-en.epub
[zh-epub]: ../../releases/latest/download/colloquial-persian-zh.epub
[en-html]: ../../releases/latest/download/colloquial-persian-en-offline.zip
[zh-html]: ../../releases/latest/download/colloquial-persian-zh-offline.zip
