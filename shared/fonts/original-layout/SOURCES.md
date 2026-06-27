# 教材排版字体

- 几何标题取自 TeX Gyre Adventor 2.501 的常规和粗体。拉丁正文取自 TeX Gyre Heros 2.004 的常规、粗体、斜体和粗斜体。这两种字体由 GUST 发布。随附 GUST Font License 1.0 和 LPPL 1.3c。[CTAN TeX Gyre](https://ctan.org/pkg/tex-gyre)
- 波斯文使用 SIL Lateef 4.400 的 Medium 和 Bold。随附 SIL Open Font License。阅读文件内保留原字体。[SIL Lateef](https://software.sil.org/lateef/)
- 中文常规字体取自 Adobe 思源黑体 CN 2.005，粗体使用项目已有的 Noto Sans CJK SC Bold。两者均附 SIL Open Font License。[Adobe 思源黑体](https://github.com/adobe-fonts/source-han-sans) · [Noto CJK](https://github.com/notofonts/noto-cjk)

构建程序根据每版书稿使用的字符制作嵌入字集。拉丁正文字集名为 Unit Print Text，标题字集名为 Unit Print Display，中文字集名为 Unit Print Han。构建时将字形转换为 TrueType 曲线，保留各款字体设计的字宽、字重和斜度。许可文本随 EPUB 和离线阅读版附送。[生成程序](../../../tools/pdf/unit_fonts.py)
