"""Bind shaped Persian glyphs to unambiguous Unicode without changing their ink.

Chromium supplies each original character in ActualText, but several readers
ignore those spans and read contextual presentation forms from the font cmap.
Give each (glyph, text) pair its own CID, preserving the original glyph and width.
"""
import argparse,re,unicodedata,json,io
from collections import Counter
from functools import lru_cache
from pathlib import Path
from pypdf import PdfReader,PdfWriter
from pypdf.generic import NameObject,NumberObject,ArrayObject,DecodedStreamObject,ByteStringObject,ContentStream,FloatObject
from fontTools.ttLib import TTFont

def cmap_parse(data):
 s=data.decode('ascii');result={}
 for part in re.findall(r'beginbfchar(.*?)endbfchar',s,re.S):
  for a,b in re.findall(r'<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>',part):result[int(a,16)]=bytes.fromhex(b).decode('utf-16-be')
 for part in re.findall(r'beginbfrange(.*?)endbfrange',s,re.S):
  for line in part.splitlines():
   seq=re.findall(r'<([0-9A-Fa-f]+)>',line)
   if not seq:continue
   start,end=int(seq[0],16),int(seq[1],16)
   if '[' in line:
    vals=[bytes.fromhex(v).decode('utf-16-be') for v in seq[2:]]
   else:
    b=bytes.fromhex(seq[2]);vals=[(int.from_bytes(b,'big')+i).to_bytes(len(b),'big').decode('utf-16-be') for i in range(end-start+1)]
   assert len(vals)==end-start+1
   result.update(zip(range(start,end+1),vals))
 return result

def arabic_text(s):
 return bool(s) and all('\u0600'<=c<='\u06ff' or '\ufb50'<=c<='\ufdff' or '\ufe70'<=c<='\ufeff' or c in '\u200c\u200d' for c in s)

def logical_unicode(s):
 return unicodedata.normalize('NFKC',s) if any('\ufb50'<=c<='\ufdff' or '\ufe70'<=c<='\ufeff' for c in s) else s

def glyph_unicode(s):
 s=logical_unicode(s)
 # The PDF shows glyphs in visual order. Keep the characters within a ligature
 # in that same order so the reader's bidi pass recovers the original word.
 if len(s)>1 and all('\u0600'<=c<='\u06ff' and unicodedata.category(c)[0] in 'LM' for c in s) and any(unicodedata.category(c).startswith('L') for c in s):s=s[::-1]
 return s

def rawbytes(obj):
 if isinstance(obj,ByteStringObject):return bytes(obj)
 return obj.original_bytes

def widths(desc):
 default=float(desc.get('/DW',1000));out={};a=desc.get('/W',[]);i=0
 while i<len(a):
  start=int(a[i]);v=a[i+1]
  if isinstance(v,ArrayObject):
   out.update({start+j:w for j,w in enumerate(v)});i+=2
  else:
   end=int(v);w=a[i+2];out.update({j:w for j in range(start,end+1)});i+=3
 return default,out

def actuals_for_span(operations,start,font,fontmap,actual):
 """Pair source characters with the glyphs in one Chromium ActualText span."""
 depth=1;cids=[];current_font=font
 for operands,op in operations[start+1:]:
  if op in (b'BDC',b'BMC'):depth+=1
  elif op==b'EMC':
   depth-=1
   if not depth:break
  elif op==b'Tf':current_font=operands[0]
  elif op in (b'Tj',b'TJ'):
   assert current_font==font,'An ActualText cluster changed font'
   for token in ([operands[0]] if op==b'Tj' else operands[0]):
    if isinstance(token,(int,float)) or type(token).__name__ in ['FloatObject','NumberObject']:continue
    b=rawbytes(token);assert len(b)%2==0
    cids.extend(int.from_bytes(b[i:i+2],'big') for i in range(0,len(b),2))
 assert depth==0 and cids
 if len(cids)==1:return [actual],False,False
 glyph_values=[logical_unicode(fontmap.original.get(cid,'')) for cid in cids]
 if actual[0].isspace() and len(actual)>1 and all(unicodedata.category(c).startswith('M') for c in actual[1:]):
  # In a vowel demonstration the nonbreaking space is the mark's carrier.
  spaces=[i for i,cid in enumerate(cids) if fontmap.is_blank(cid)]
  ink=[i for i in range(len(cids)) if i not in spaces]
  if len(spaces)==1 and len(ink)==len(actual)-1:
   values=[None]*len(cids);values[spaces[0]]=actual[0]
   for i,mark in zip(ink,reversed(actual[1:])):values[i]=mark
   return values,False,False
 if (actual and arabic_text(actual) and unicodedata.category(actual[0]).startswith('L')
     and all(unicodedata.category(c).startswith('M') for c in actual[1:])):
  advancing=[i for i,cid in enumerate(cids) if fontmap.widths.get(cid,fontmap.default)>0]
  if len(advancing)==1 and all(not fontmap.is_blank(cid) for cid in cids):
   return [actual if i==advancing[0] else '\u2060' for i in range(len(cids))],False,True
 actual_letters=''.join(c for c in actual if unicodedata.category(c).startswith('L'))
 actual_marks=''.join(c for c in actual if unicodedata.category(c).startswith('M'))
 if actual_letters and actual_marks and len(actual_letters)+len(actual_marks)==len(actual):
  # Some Lateef mark alternates have no Unicode in the embedded subset.
  # Chromium identifies the grapheme. Its base has a known reading and the
  # remaining inked glyphs have zero advance, one for each combining mark.
  bases=[i for i,v in enumerate(glyph_values) if v==actual_letters]
  if len(actual_letters)==1 and len(bases)==1 and len(cids)==1+len(actual_marks):
   base=bases[0]
   accents=[i for i in range(len(cids)) if i!=base]
   if all(fontmap.widths.get(cids[i],fontmap.default)==0 and not fontmap.is_blank(cids[i])
          and (glyph_values[i] in ('','\x00','\ufffd') or glyph_values[i] in actual_marks) for i in accents):
    return [actual if i==base else '\u2060' for i in range(len(cids))],False,True
  mark_indices=[i for i,v in enumerate(glyph_values) if v and all(unicodedata.category(c).startswith('M') for c in v)]
  base_indices=[i for i in range(len(cids)) if i not in mark_indices]
  if len(base_indices)==1 and Counter(''.join(glyph_values[i] for i in mark_indices))==Counter(actual_marks):
   base=base_indices[0];mapped=glyph_values[base]
   # Contextual alternates can have a null cmap entry even though Chromium's
   # ActualText identifies the grapheme. Require every other glyph to account
   # exactly for its marks before binding that one visible base to the source.
   if mapped in ['', '\x00', '\ufffd', actual_letters] and not fontmap.is_blank(cids[base]):
    # WORD JOINER is a format control, not Unicode whitespace. FEFF would be
    # treated as a word separator by PDF.js when a raised mark has an offset.
    return [actual if i==base else '\u2060' for i in range(len(cids))],False,True
 if all(glyph_values) and Counter(unicodedata.normalize('NFD',''.join(glyph_values)))==Counter(unicodedata.normalize('NFD',actual)):
  bases=[i for i,v in enumerate(glyph_values) if any(unicodedata.category(c).startswith('L') for c in v)]
  if len(bases)==1 and unicodedata.category(actual[0]).startswith('L') and all(unicodedata.category(c).startswith('M') for c in actual[1:]) and all(i==bases[0] or all(unicodedata.category(c).startswith('M') for c in v) for i,v in enumerate(glyph_values)):
   # One grapheme may have several independently positioned font glyphs.
   # Its base carries the complete Unicode sequence; mark subglyphs retain
   # their ink and are not emitted again as separate copied characters.
   return [actual if i==bases[0] else '\u2060' for i in range(len(cids))],False,True
  return glyph_values,False,False
 controls=[c for c in actual if c in '\u200c\u200d'];letters=''.join(c for c in actual if c not in '\u200c\u200d')
 visible=[cid for cid in cids if not fontmap.is_blank(cid)]
 if not visible and len(actual)==len(cids) and all(c.isspace() or c in '\u200c\u200d' for c in actual):
  return list(reversed(actual)),True,False
 spaces=[c for c in actual if c.isspace()]
 if len(spaces)==len(cids)-len(visible) and Counter(unicodedata.normalize('NFD',''.join(glyph_unicode(fontmap.original[cid]) for cid in visible)))==Counter(unicodedata.normalize('NFD',''.join(c for c in actual if not c.isspace()))):
  space_iter=iter(reversed(spaces))
  return [next(space_iter) if fontmap.is_blank(cid) else logical_unicode(fontmap.original[cid]) for cid in cids],False,False
 assert len(visible)==1 and len(letters)==1 and len(controls)==len(cids)-1,('Review a multi-glyph ActualText cluster',repr(actual),cids)
 assert glyph_unicode(fontmap.original[visible[0]])==letters
 control_iter=iter(reversed(controls))
 return [next(control_iter) if fontmap.is_blank(cid) else letters for cid in cids],True,False

@lru_cache(maxsize=2)
def lateef_shapes(face):
 path=Path(__file__).resolve().parents[2]/'shared/fonts/original-layout'/(face+'.ttf')
 if face not in ('Lateef-Medium','Lateef-Bold') or not path.is_file():return {}
 with TTFont(path) as font:
  suffix={'init':'<initial>','medi':'<medial>','fina':'<final>'}
  names={}
  for gid,name in enumerate(font.getGlyphOrder()):
   match=re.fullmatch(r'uni([0-9A-Fa-f]{4})\.(init|medi|fina)',name)
   if match:names[gid]=(chr(int(match[1],16)),suffix[match[2]])
  return names

class FontMap:
 def __init__(self,obj):
  self.obj=obj;self.desc=obj['/DescendantFonts'][0].get_object();self.mapping=cmap_parse(obj['/ToUnicode'].get_object().get_data());self.original=dict(self.mapping);self.default,self.widths=widths(self.desc);self.alias={};self.new_gids={};self.source_cids={};self.font_program=None;self.original_gid=self.desc.get('/CIDToGIDMap','/Identity')
  self.gid_data=self.original_gid.get_object().get_data() if self.original_gid!='/Identity' else None
  self.next=max([0,*self.mapping,*self.widths,(len(self.gid_data)//2-1 if self.gid_data else 0)])+1
  for k,v in list(self.mapping.items()):self.mapping[k]=glyph_unicode(v)
 def encode(self,cid,actual):
  val=glyph_unicode(actual if actual is not None else self.original.get(cid,''))
  # A standalone contextual letter can be emitted in logical or visual order
  # by Chromium. Its original presentation-form tag fixes the joiner side.
  if '\u200d' in val:
   base=val.replace('\u200d','');original=self.original.get(cid,'')
   shape=unicodedata.decomposition(original).split()[0] if len(original)==1 and unicodedata.decomposition(original) else None
   if shape is None and original==base:
    gid=int.from_bytes(self.gid_data[2*cid:2*cid+2],'big') if self.gid_data else cid
    face=str(self.obj.get('/BaseFont','')).split('+')[-1].lstrip('/')
    nominal,alternate=lateef_shapes(face).get(gid,(None,None))
    if nominal==base:shape=alternate
   if len(base)==1 and unicodedata.category(base).startswith('L'):
    if shape=='<initial>' and val.count('\u200d')==1:val='\u200d'+base
    elif shape=='<final>' and val.count('\u200d')==1:val=base+'\u200d'
    elif shape=='<medial>' and val.count('\u200d')==2:val='\u200d'+base+'\u200d'
  if not val:raise ValueError(f'Missing source Unicode for CID {cid}')
  if actual is None:return cid
  key=(cid,val)
  if key not in self.alias:
   n=self.next;self.next+=1;assert n<=65535;self.alias[key]=n;self.mapping[n]=val
   self.new_gids[n]=int.from_bytes(self.gid_data[cid*2:cid*2+2],'big') if self.gid_data else cid
   self.source_cids[n]=cid
   self.widths[n]=self.widths.get(cid,NumberObject(int(self.default)))
  return self.alias[key]
 def is_blank(self,cid):
  if self.font_program is None:
   program=self.desc['/FontDescriptor'].get_object()['/FontFile2'].get_object().get_data();self.font_program=TTFont(io.BytesIO(program))
  gid=int.from_bytes(self.gid_data[cid*2:cid*2+2],'big') if self.gid_data else cid
  return self.font_program['glyf'][self.font_program.getGlyphOrder()[gid]].numberOfContours==0
 def append_control(self,cid,control):
  return self.encode(self.source_cids.get(cid,cid),self.mapping[cid]+control)
 def commit(self,w):
  pairs=sorted(self.mapping.items());lines=['/CIDInit /ProcSet findresource begin','12 dict begin','begincmap','/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def','/CMapName /PersianUnicode def','/CMapType 2 def','1 begincodespacerange','<0000> <FFFF>','endcodespacerange']
  for start in range(0,len(pairs),100):
   chunk=pairs[start:start+100];lines.append(f'{len(chunk)} beginbfchar');lines.extend(f'<{cid:04X}> <{text.encode("utf-16-be").hex().upper()}>' for cid,text in chunk);lines.append('endbfchar')
  lines+=['endcmap','CMapName currentdict /CMap defineresource pop','end','end'];stream=DecodedStreamObject();stream.set_data(('\n'.join(lines)+'\n').encode());self.obj[NameObject('/ToUnicode')]=w._add_object(stream.flate_encode())
  if self.new_gids:
   mapping=bytearray()
   for cid in range(self.next):
    gid=self.new_gids.get(cid,int.from_bytes(self.gid_data[cid*2:cid*2+2],'big') if self.gid_data else cid);mapping.extend(gid.to_bytes(2,'big'))
   stream=DecodedStreamObject();stream.set_data(bytes(mapping));self.desc[NameObject('/CIDToGIDMap')]=w._add_object(stream.flate_encode())
   a=ArrayObject()
   for cid in self.new_gids:a.extend([NumberObject(cid),ArrayObject([self.widths[cid]])])
   self.desc[NameObject('/W')]=ArrayObject(list(self.desc.get('/W',[]))+list(a))

def text_streams(writer, include_forms):
 """Chromium can enclose individually positioned or rotated lines in Form XObjects."""
 seen=set()
 def visit(resource_dict):
  xobjects=resource_dict.get('/XObject', {})
  for ref in xobjects.values():
   obj=ref.get_object()
   if obj.get('/Subtype')!='/Form' or ref.idnum in seen:continue
   seen.add(ref.idnum)
   resources=obj.get('/Resources',resource_dict)
   yield obj, resources, True
   yield from visit(resources)
 for number,page in enumerate(writer.pages,1):
  resources=page['/Resources']
  yield number,page,resources,False
  if include_forms:
   for obj,local,is_form in visit(resources):
    yield number,obj,local,is_form

def repair(source,target,font_family='Vazirmatn',include_forms=False):
 w=PdfWriter(clone_from=str(source));maps={};changed=0;span_count=0;attached_controls=0;contextual_clusters=0;grapheme_clusters=0;combining_scopes=set();empty_source_spans=0
 for page_number,page,resources,is_form in text_streams(w,include_forms):
  font_resources=resources.get('/Font',{});local={}
  for name,ref in font_resources.items():
   obj=ref.get_object()
   if font_family not in str(obj.get('/BaseFont','')):continue
   key=ref.idnum
   if key not in maps:maps[key]=FontMap(obj)
   local[name]=maps[key]
  if not local:continue
  cs=ContentStream(page if is_form else page.get_contents(),w);out=[];marks=[];font=None;graphics=[];pending_control='';pending_font=None;pending_scope=None;last_native=None;char_spacing=0
  for operation_index,(operands,op) in enumerate(cs.operations):
   if op==b'q':graphics.append((font,char_spacing))
   elif op==b'Q':font,char_spacing=graphics.pop()
   elif op==b'Tf':font=operands[0]
   elif op==b'Tc':char_spacing=float(operands[0])
   elif op==b'BT':
    scope=tuple(m['mcid'] for m in marks if m['mcid'] is not None)
    if pending_control:assert scope==pending_scope,'A format control crossed a semantic text boundary'
    if last_native and last_native['scope']!=scope:last_native=None
   if op in (b'BDC',b'BMC'):
    actual=None;skip=False
    if op==b'BDC' and hasattr(operands[1],'get'):
     a=operands[1].get('/ActualText')
     if a is not None:
      actual=str(a);skip=arabic_text(actual)
      if skip:span_count+=1
      assert len(operands[1])==1,'Review marked-content attributes before rewriting'
    elif op==b'BMC' and operands[0]=='/ReversedChars':skip=True
    mcid=int(operands[1]['/MCID']) if op==b'BDC' and hasattr(operands[1],'get') and '/MCID' in operands[1] else None
    marks.append({'skip':skip,'actual':actual,'used':False,'out_index':len(out),'start':operation_index,'glyph_actuals':None,'cursor':0,'mcid':mcid,'preserve_actual':False,'original_operands':operands})
    out.append(None if skip else (operands,op))
    continue
   if op==b'EMC':
    m=marks.pop()
    if m['mcid'] is not None:assert not pending_control,('A format control has no visible glyph in its semantic span',page_number,m['mcid'])
    if m['actual'] is not None and (m['skip'] or m['preserve_actual']):
     if not m['used']:
      # Chromium can emit an empty tag on the preceding page when a block
      # moves to the next page. Only the immediately empty tag is discarded;
      # the book verifier still requires every visible source occurrence.
      assert operation_index==m['start']+1,('ActualText did not cover a Persian glyph',page_number,operation_index,repr(m['actual']),str(font),m['start'])
      empty_source_spans+=1
     else:assert m['cursor']==len(m['glyph_actuals']),'Not all ActualText glyphs were consumed'
    if not m['skip']:out.append((operands,op))
    continue
   if op in (b'Tj',b'TJ') and font in local:
    active=next((m for m in reversed(marks) if m['actual'] is not None),None)
    if active and not active['skip'] and not active['preserve_actual']:
     out[active['out_index']]=None;active['skip']=True;span_count+=1
    seq=list(operands[0]) if op==b'TJ' else [operands[0]];new=ArrayObject()
    scope=tuple(m['mcid'] for m in marks if m['mcid'] is not None)
    if last_native and last_native['scope']!=scope:last_native=None
    for token in seq:
     if isinstance(token,(int,float)) or type(token).__name__ in ['FloatObject','NumberObject']:new.append(token);continue
     b=rawbytes(token);assert len(b)%2==0
     if active:
      if active['glyph_actuals'] is None:
       active['glyph_actuals'],cluster,grapheme=actuals_for_span(cs.operations,active['start'],font,local[font],active['actual']);contextual_clusters+=int(cluster);grapheme_clusters+=int(grapheme)
       if grapheme:
        assert scope,'A combining grapheme requires a semantic scope'
        combining_scopes.add((page_number,scope[-1]))
     for i in range(0,len(b),2):
      cid=int.from_bytes(b[i:i+2],'big');actual=active['glyph_actuals'][active['cursor']] if active else None
      if active:active['cursor']+=1
      if actual in ('\u200c','\u200d'):
       assert char_spacing==0 and local[font].is_blank(cid),('A format-control replacement must preserve spacing and ink',page_number,repr(active['actual']),cid,char_spacing)
       new.append(FloatObject(-float(local[font].widths.get(cid,local[font].default))))
       if last_native and last_native['font']==font:
        previous=int.from_bytes(rawbytes(last_native['container'][last_native['token']]),'big')
        replacement=local[font].append_control(previous,actual)
        last_native['container'][last_native['token']]=ByteStringObject(replacement.to_bytes(2,'big'))
       else:
        pending_control+=actual;pending_font=font;pending_scope=scope
       attached_controls+=1
       continue
      blank=local[font].is_blank(cid)
      if pending_control:
       assert pending_font==font,'Format control crossed a font boundary'
       if blank:
        assert char_spacing==0
        pending_control+=glyph_unicode(actual if actual is not None else local[font].original[cid])
        new.append(FloatObject(-float(local[font].widths.get(cid,local[font].default))))
        continue
       actual=pending_control+glyph_unicode(actual if actual is not None else local[font].original[cid])
       pending_control='';pending_font=None;pending_scope=None
      cid=local[font].encode(cid,actual);new.append(ByteStringObject(cid.to_bytes(2,'big')))
      last_native=None if blank else {'font':font,'container':new,'token':len(new)-1,'scope':scope}
     if active:active['used']=True
     changed+=1
    op=b'TJ';operands=[new]
   out.append((operands,op))
  assert not marks and not graphics and not pending_control
  cs.operations=[r for r in out if r is not None]
  if is_form:page.set_data(cs.get_data())
  else:
   stream=DecodedStreamObject();stream.set_data(cs.get_data());page[NameObject('/Contents')]=w._add_object(stream.flate_encode())
 for mapping in maps.values():mapping.commit(w)
 with Path(target).open('wb') as f:w.write(f)
 return {'fonts':len(maps),'source_actualtext_spans':span_count,'empty_source_spans':empty_source_spans,'rewritten_text_operands':changed,'aliased_cids':sum(len(m.alias) for m in maps.values()),'controls_attached_to_visible_glyphs':attached_controls,'contextual_control_clusters':contextual_clusters,'combining_grapheme_clusters':grapheme_clusters,'combining_semantic_scopes':[{'page':p,'mcid':m} for p,m in sorted(combining_scopes)],'method':'Original shaped glyph IDs and widths retained; authoritative Unicode recovered from Chromium ActualText and normalized presentation forms.'}
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('source',type=Path);ap.add_argument('target',type=Path);ap.add_argument('--report',type=Path);args=ap.parse_args();r=repair(args.source,args.target)
 if args.report:args.report.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps({k:v for k,v in r.items() if k!='combining_semantic_scopes'},ensure_ascii=False))
