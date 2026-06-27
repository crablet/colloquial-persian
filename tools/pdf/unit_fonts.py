"""Prepare the textbook's embedded typefaces from the licensed source fonts."""
from fontTools import subset
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont


def print_face(source, target, characters, family, style):
    # Use the type designer's outlines and advances for each weight and style.
    with TTFont(source) as font:
        options = subset.Options()
        options.drop_tables.append('FFTM')
        options.layout_features = ['*']
        selected = subset.Subsetter(options=options)
        selected.populate(text=characters)
        selected.subset(font)
        order = font.getGlyphOrder()
        originals = font.getGlyphSet()
        units = font['head'].unitsPerEm
        glyphs = {}
        for name in order:
            pen = TTGlyphPen(originals)
            quadratic = Cu2QuPen(pen, max_err=.5, reverse_direction=True)
            originals[name].draw(quadratic)
            glyphs[name] = pen.glyph()

        builder = FontBuilder(units, isTTF=True)
        builder.setupGlyphOrder(order)
        builder.setupCharacterMap(font.getBestCmap())
        builder.setupGlyf(glyphs)
        builder.setupHorizontalMetrics(font['hmtx'].metrics)
        h = font['hhea']
        builder.setupHorizontalHeader(ascent=h.ascent, descent=h.descent, lineGap=h.lineGap)
        os2 = font['OS/2']
        builder.setupOS2(sTypoAscender=os2.sTypoAscender, sTypoDescender=os2.sTypoDescender,
                         sTypoLineGap=os2.sTypoLineGap, usWinAscent=os2.usWinAscent,
                         usWinDescent=os2.usWinDescent, usWeightClass=os2.usWeightClass,
                         fsSelection=os2.fsSelection & 0x7f)
        names = {'familyName': family, 'styleName': style, 'fullName': family + ' ' + style,
                 'psName': target.stem, 'uniqueFontIdentifier': target.stem, 'version': 'Version 1.000'}
        for key, name_id in [('copyright', 0), ('licenseDescription', 13), ('licenseInfoURL', 14)]:
            value = font['name'].getDebugName(name_id)
            if value:
                names[key] = value
        builder.setupNameTable(names)
        builder.setupPost(italicAngle=font['post'].italicAngle)
        builder.setupMaxp()
        builder.font['head'].macStyle = font['head'].macStyle
        for tag in ('GDEF', 'GPOS', 'GSUB', 'kern'):
            if tag in font:
                builder.font[tag] = font[tag]
        builder.save(target)
