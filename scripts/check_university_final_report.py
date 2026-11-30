"""Contrôle indépendant du PDF : pagination, références, marges et rendu de chaque page."""
import hashlib
import json
from pathlib import Path
import re
import pdfplumber
import pypdfium2 as pdfium
from PIL import Image, ImageDraw

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports/final_report_20261128'
RENDER=ROOT/'docs/rapport_WebCognitive_assets/rendered'


def norm(text):return ' '.join(text.split())


def main():
    RENDER.mkdir(parents=True,exist_ok=True)
    pdf=ROOT/'docs/rapport-WebCognitive.pdf'
    layout=json.loads((OUT/'word_layout.json').read_text(encoding='utf-8-sig'))
    manifest=json.loads((OUT/'content_manifest.json').read_text(encoding='utf-8'))
    with pdfplumber.open(pdf) as doc:
        texts=[p.extract_text() or '' for p in doc.pages]
        normalized=[norm(t) for t in texts]
        assert len(doc.pages)==layout['Pages']
        first=next(i+1 for i,t in enumerate(normalized) if t.startswith('WebCognitive Engine Introduction générale'))
        list_entries=[]
        for group in layout['Lists']:
            for line in group['Result'].split('\r'):
                match=re.match(r'^(.*?)\t(\d+)\s*$',line.strip())
                if match:list_entries.append((norm(match[1]),int(match[2])))
        heading_checks=[]
        for h in layout['Headings']:
            expected=norm(h['text'])
            matches=[page for title,page in list_entries if title==expected]
            assert len(matches)==1,(expected,matches)
            physical=matches[0]+first-1
            assert expected in normalized[physical-1],(expected,physical)
            heading_checks.append({'title':expected,'page':matches[0],'physical':physical})
        captions=[]
        for kind,key in [('Figure','figures'),('Tableau','tables')]:
            for item in manifest[key]:
                expected=norm(f"{kind} {item['number']} — {item['title']}")
                matches=[p for title,p in list_entries if title==expected]
                assert len(matches)==1,(expected,matches)
                actual=[i+1-first+1 for i,t in enumerate(normalized) if i+1>=first and expected in t]
                assert matches[0] in actual,(expected,matches,actual)
                captions.append({'caption':expected,'page':matches[0]})
        bounds=[];empty=[];fonts={};sizes=[]
        for i,page in enumerate(doc.pages):
            sizes.append((round(page.width,1),round(page.height,1)))
            body=[c for c in page.chars if 66<c['top']<780]
            for c in body:
                fonts[c['fontname']]=fonts.get(c['fontname'],0)+1
                if c['text'].strip() and (c['x0']<83.5 or c['x1']>526):
                    bounds.append({'page':i+1,'text':c['text'],'x0':c['x0'],'x1':c['x1']})
            if i>0 and len(texts[i])<80 and not page.images:empty.append(i+1)
        assert not empty,empty
        (OUT/'pdf_all_text.txt').write_text('\n\n'.join(f'PAGE {i+1}\n{t}' for i,t in enumerate(texts)),encoding='utf-8')
        (OUT/'margin_findings.json').write_text(json.dumps(bounds,ensure_ascii=False,indent=2),encoding='utf-8')
    rendered=pdfium.PdfDocument(pdf)
    thumbs=[]
    for i in range(len(rendered)):
        image=rendered[i].render(scale=1.3).to_pil().convert('RGB');image.save(RENDER/f'page_{i+1:02}.png')
        image.thumbnail((230,325));tile=Image.new('RGB',(250,350),'#e8e8e8');tile.paste(image,((250-image.width)//2,0));ImageDraw.Draw(tile).text((10,330),str(i+1),fill='black');thumbs.append(tile)
    for n in range(0,len(thumbs),12):
        sheet=Image.new('RGB',(1000,1050),'white')
        for j,im in enumerate(thumbs[n:n+12]):sheet.paste(im,((j%4)*250,(j//4)*350))
        sheet.save(RENDER/f'planche_{n//12+1}.png')
    toc=list(rendered.get_toc())
    before=json.loads((OUT/'protected_before.json').read_text())
    changed=[p for p,h in before.items() if not (ROOT/p).is_file() or hashlib.sha256((ROOT/p).read_bytes()).hexdigest()!=h]
    assert not changed,changed
    result={'pages':len(rendered),'rendered_pages':len(thumbs),'figures':len(manifest['figures']),'tables':len(manifest['tables']),
            'headings_verified':heading_checks,'captions_verified':captions,'empty_pages':empty,'margin_findings':len(bounds),
            'paper_sizes':sorted(set(sizes)),'fonts':fonts,'pdf_bookmarks':len(toc),'protected_files_checked':len(before),'protected_files_changed':changed,
            'sha256':hashlib.sha256(pdf.read_bytes()).hexdigest()}
    (OUT/'quality_check.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in ['headings_verified','captions_verified','fonts']},ensure_ascii=True,indent=2))


if __name__=='__main__':main()
