# 波斯语口语 · Colloquial Persian

**简体中文** · [English](README.en.md)

Abdi Rafiee 的波斯语入门教材，以德黑兰日常口语为主。17 个单元从同事见面时的一声 **سلام**（*salām*，你好）写到街头问路、餐馆点菜和就医。两本电子书均据 Routledge 2011 年第三版排印，保留波斯文和拉丁转写，分别用中文和英文讲解。

## 下载与阅读

| 讲解语言 | 下载最新版 |
| --- | --- |
| 简体中文 | [PDF][zh-pdf] · [EPUB][zh-epub] · [离线网页 ZIP][zh-html] |
| English | [PDF][en-pdf] · [EPUB][en-epub] · [离线网页 ZIP][en-html] |

PDF 适合阅读或打印，EPUB 保留原页版式。离线网页包解压后，用浏览器打开 `index.html` 即可阅读。[查看所有版本](../../releases)

<p align="center">
  <a href="docs/images/unit-01-zh-p02.png"><img src="docs/images/unit-01-zh-p02.png" width="49%" alt="中文版书内第 2 页，问候与告别的对话和词汇"></a>
  <a href="docs/images/unit-01-zh-p03.png"><img src="docs/images/unit-01-zh-p03.png" width="49%" alt="中文版书内第 3 页，问候语的用法和配对练习"></a>
</p>

## 关于这个版本

两版电子书各 489 页，沿用原著 *Colloquial Persian: The Complete Course for Beginners* 的页序。波斯文和拉丁转写都可以搜索、复制，目录和索引中的页码可以跳转。

中文版沿用已有中文译稿，英文版依据第三版扫描本和已有转录整理。原书少数题干、答案或转写之间有出入，具体取舍可查编校记录。英文版书内第 136 页的问路图、第 214 页的天气图和第 226 页的纸币硬币均采用第三版原书图版。漫画和其余教学示意图经过重绘，封面背景和五幅实景图按原构图重新生成。图注中的摄影署名属于原书照片。[八处编校记录](books/zh/editorial-notes.json) · [逐页核对记录](books/zh/page-reviews.json)

## 参与校订

发现错字、转写差异或排版问题，可以在 Issues 中注明所读语版、单元或书内页码，并附上原句和建议改法。也可以直接修改对应语言的书稿并提交 Pull Request。[报告勘误](../../issues) · [中文书稿](books/zh/chapters/) · [英文书稿](books/en/chapters/)

<details>
<summary>编辑书稿与本地构建</summary>

两版的 `book.json` 记录章节顺序。第一单元使用独立的 XML 书稿，其余章节按原页组织。修订时请保留页码对应关系、跳转锚点、波斯文半空格和转写的重音下划线。[中文书目](books/zh/book.json) · [英文书目](books/en/book.json) · [中文第一单元](books/zh/original-layout/unit-01.xml) · [英文第一单元](books/en/original-layout/unit-01.xml)

在项目根目录使用 Python 3.11 或更高版本安装依赖。

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

PDF 导出使用 Chrome 或 Chromium。可以用 `PERSIAN_BOOK_CHROME` 指定浏览器路径，也可以用 `python -m playwright install chromium` 安装 Chromium。以下命令分别构建两版。

```sh
python build.py zh
python build.py en
```

成品位于 `dist/`，离线网页入口分别为 `dist/zh/index.html` 和 `dist/en/index.html`。可用 `--format pdf`、`--format epub` 或 `--format html` 单独导出一种格式，也可用 `--output-dir` 指定输出目录。

</details>

## 版权与许可

仓库附有 GNU AGPL v3 许可。原著、译文、录音及出版标志的公开分发遵循各权利人的授权，字体和 PDF.js 各有随附许可。[项目许可](LICENSE) · [原书版权页](books/en/chapters/copyright.html) · [字体许可](shared/fonts/) · [PDF.js 许可](vendor/pdfjs/LICENSE)

[zh-pdf]: ../../releases/latest/download/colloquial-persian-zh.pdf
[en-pdf]: ../../releases/latest/download/colloquial-persian-en.pdf
[zh-epub]: ../../releases/latest/download/colloquial-persian-zh.epub
[en-epub]: ../../releases/latest/download/colloquial-persian-en.epub
[zh-html]: ../../releases/latest/download/colloquial-persian-zh-offline.zip
[en-html]: ../../releases/latest/download/colloquial-persian-en-offline.zip
