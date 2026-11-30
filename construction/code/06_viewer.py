"""Write a self-contained HTML page that shows a document with its questions, answers, hops and evidence boxes."""
import base64
import html
import json
import mimetypes
from _dataset import arguments, inside, load_example, output_dir


def make_view(dataset, doc, output):
    root, document, questions, annotations = load_example(dataset, doc)
    image = inside(root, questions[0]['image'])
    mime = mimetypes.guess_type(image.name)[0] or 'image/png'
    image_data = 'data:' + mime + ';base64,' + base64.b64encode(image.read_bytes()).decode('ascii')
    rows = []
    for q in questions:
        a = annotations[q['id']]
        rows.append({'id': q['id'], 'question': q['question'], 'canonical_answer': a['canonical_answer'],
                     'reference_solution': a['reference_solution'], 'hops': a['hops'], 'evidence': a['evidence']})
    payload = json.dumps(rows, ensure_ascii=False).replace('<', '\\u003c')
    title = html.escape(doc + ' · ' + document['title'])
    page = r"""<!doctype html><html lang="en"><meta charset="utf-8"><title>__TITLE__</title>
<style>*{box-sizing:border-box}body{margin:0;font:16px/1.6 system-ui,sans-serif;color:#192c38}header{padding:12px 20px;border-bottom:1px solid #ccd5dd}h1{font-size:19px}main{display:grid;grid-template-columns:60% 40%;height:85vh}.picture,aside{overflow:auto;padding:14px}.sheet{position:relative}img{width:100%;display:block}svg{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f2f5f7;padding:12px}button,select{font:inherit}aside{border-left:1px solid #ccd5dd}@media(max-width:900px){main{display:block;height:auto}.picture{height:70vh}}</style>
<header><h1>__TITLE__</h1><select id="questions"></select> <button id="toggle">Evidence boxes</button></header>
<main><div class="picture"><div class="sheet"><img id="image" src="__IMAGE__"><svg id="boxes"></svg></div></div><aside id="content"></aside></main>
<script>const rows=__DATA__,selector=document.querySelector('#questions'),content=document.querySelector('#content'),image=document.querySelector('#image'),boxes=document.querySelector('#boxes');let visible=true;
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
rows.forEach((r,i)=>selector.add(new Option(r.id,i)));
function show(){const r=rows[+selector.value];content.innerHTML=`<h2>${esc(r.id)}</h2><p>${esc(r.question).replace(/\n/g,'<br>')}</p><h2>Reference answer</h2><pre>${esc(r.canonical_answer)}</pre><h2>Reference solution</h2>`+r.reference_solution.map(s=>`<p>${esc(s.text)}</p>`).join('')+`<h2>Hops</h2><pre>${esc(JSON.stringify(r.hops,null,2))}</pre>`;boxes.setAttribute('viewBox',`0 0 ${image.naturalWidth} ${image.naturalHeight}`);boxes.innerHTML=visible?r.evidence.map(e=>{const[x1,y1,x2,y2]=e.bbox_xyxy;return`<rect x="${x1}" y="${y1}" width="${x2-x1}" height="${y2-y1}" stroke="#d16a00" stroke-width="5" fill="#ffb040" fill-opacity=".1"><title>${esc(e.region_id)}</title></rect>`}).join(''):''}
selector.onchange=show;image.onload=show;document.querySelector('#toggle').onclick=()=>{visible=!visible;show()};if(image.complete)show();</script></html>"""
    page = page.replace('__TITLE__', title).replace('__IMAGE__', image_data).replace('__DATA__', payload)
    target = output_dir(output) / (doc + '_viewer.html')
    target.write_text(page, encoding='utf8')
    return target


if __name__ == '__main__':
    args = arguments(__doc__)
    print(make_view(args.dataset, args.doc, args.output))
