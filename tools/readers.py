"""Package chapter XHTML, navigation, images and embedded-font notices for offline reading."""
import os
import zipfile
from datetime import datetime, timezone
from xml.etree import ElementTree as ET

EPUB = 'http://www.idpf.org/2007/ops'
OPF = 'http://www.idpf.org/2007/opf'
DC = 'http://purl.org/dc/elements/1.1/'
MEDIA = {'.xhtml':'application/xhtml+xml', '.css':'text/css', '.ttf':'font/ttf', '.otf':'font/otf',
         '.png':'image/png', '.jpg':'image/jpeg', '.svg':'image/svg+xml'}


def package_epub(meta, chapters, reader, dest, *, fixed_layout=False):
    package = ET.Element('package', {'xmlns': OPF, 'version':'3.0', 'unique-identifier':'book-id'})
    metadata = ET.SubElement(package, 'metadata', {'xmlns:dc': DC})
    for tag, key in [('identifier','identifier'),('title','title'),('language','language'),('creator','author')]:
        attrs = {'id':'book-id'} if tag == 'identifier' else {}
        ET.SubElement(metadata, 'dc:'+tag, attrs).text = meta[key]
    now = datetime.fromtimestamp(int(os.environ.get('SOURCE_DATE_EPOCH','0')), timezone.utc) if 'SOURCE_DATE_EPOCH' in os.environ else datetime.now(timezone.utc)
    ET.SubElement(metadata,'meta',{'property':'dcterms:modified'}).text=now.strftime('%Y-%m-%dT%H:%M:%SZ')
    if fixed_layout:
        ET.SubElement(metadata, 'meta', {'property':'rendition:layout'}).text = 'pre-paginated'
        ET.SubElement(metadata, 'meta', {'property':'rendition:spread'}).text = 'none'
    manifest = ET.SubElement(package,'manifest')
    ids = {}
    with zipfile.ZipFile(dest, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        archive.writestr('mimetype','application/epub+zip',compress_type=zipfile.ZIP_STORED)
        archive.writestr('META-INF/container.xml',
            '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
            '<rootfile full-path="EPUB/book.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        for i, path in enumerate(sorted(p for p in reader.rglob('*') if p.is_file())):
            href = path.relative_to(reader).as_posix()
            ids[href] = f'r{i}'
            attrs={'id':ids[href], 'href':href, 'media-type':MEDIA[path.suffix]}
            if href == 'toc.xhtml':
                attrs['properties']='nav'
            if href == 'assets/001-cover-background.jpg':
                attrs['properties']='cover-image'
            if path.suffix == '.xhtml':
                tree=ET.parse(path)
                if tree.find('.//{http://www.w3.org/2000/svg}svg') is not None:
                    attrs['properties']=(attrs.get('properties','')+' svg').strip()
            ET.SubElement(manifest, 'item', attrs)
            archive.write(path,'EPUB/'+href)
        spine=ET.SubElement(package,'spine')
        if not fixed_layout:
            ET.SubElement(spine,'itemref',{'idref':ids['toc.xhtml'],'linear':'no'})
        for name in chapters:
            ET.SubElement(spine,'itemref',{'idref':ids[name+'.xhtml']})
        licence_ref = ET.SubElement(spine,'itemref',{'idref':ids['font-licenses.xhtml'],'linear':'no'})
        if fixed_layout:
            licence_ref.set('properties', 'rendition:layout-reflowable')
        archive.writestr('EPUB/book.opf',ET.tostring(package,encoding='utf-8',xml_declaration=True))
