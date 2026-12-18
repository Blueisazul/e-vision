"""Deterministic, evidence-linked analysis; counts describe this sample only."""
from __future__ import annotations
import re, json, zipfile, io
from collections import Counter, defaultdict

STOP=set('a an and the for with to of in on by from as is are this that it women woman men shirt shirts tee tees t shirt tshirt tshirts christmas xmas gift popular bestseller now'.split())
GENERIC={'shirt','shirts','tee','tees','tshirt','tshirts','gift','gifts','christmas','winter','family','santa','holiday','clothing','apparel','cute','funny','long','sleeve','sleeved','colors','color','comfort','cotton','size','plus','women s','womens','mens','kids','youth','unisex','merry','festive','matching','crew','outfit','graphic','gildan','claus','cozy','custom','name','girls','green','ladies','party','photo','tree','snowflake'}
PRODUCT_CONCEPTS={'snowman','reindeer','sleigh','koala','kangaroo','solstice','yule','forest','village','snowy village','winter forest'}
THEMES={'vintage','festive','merry','snowflake','tree','village','solstice','yule','winter forest','snowy village'}
ATTRIBUTES={'long','short','sleeve','sleeved','cotton','colors','color','comfort','size','plus','unisex','adult','youth','graphic','themed','print','crew','outfit','cozy'}
AMBIGUOUS={'women s','t-shirt','t-shirts','sweatshirt','sweatshirts','shirt','shirts','tee','tees','clothing','apparel'}

def classify_concept(concept):
 if concept in PRODUCT_CONCEPTS:return 'specific_concept'
 if concept in THEMES:return 'theme'
 if concept in ATTRIBUTES:return 'descriptive_attribute'
 if concept in AMBIGUOUS:return 'ambiguous_fragment'
 if concept in GENERIC:return 'generic_term'
 if len(concept.split())>1:return 'ambiguous_fragment'
 return 'generic_term'
SYNONYMS={
 'christmas':['xmas','x mas','noel','navidad','natal','weihnachten'],
 'family':['matching family','family matching','group'],
 'personalized':['personalised','custom name','customized','monogram'],
 'vintage':['retro','90s','old fashioned'],
 'snowman':['snow man','frosty'], 'santa':['santa claus'], 'reindeer':['rudolph'],
 'winter forest':['pine forest','winter tree','snowy forest'],
}
INTENTS={'gift':['gift','present'],'personalization':['custom','personalized','personalised','monogram','name'],'apparel':['shirt','tee','sweatshirt','hoodie','jumper'], 'audience':['women','men','kids','toddler','family','couple']}

def norm(s): return re.sub(r'\s+',' ',re.sub(r'[^\w\s-]',' ',s.casefold())).strip()
def canonical(token):
 n=norm(token)
 for root,alts in SYNONYMS.items():
  if n==norm(root) or n in map(norm,alts): return root
 return n
def terms(text):
 words=re.findall(r"[\w'-]+",text.casefold())
 return [canonical(w) for w in words if canonical(w) not in STOP and len(w)>2]
def analyze(captures):
 docs=[]; listing_docs=defaultdict(list)
 for i,p in enumerate(captures):
  fields={'title':p['title'],'tags':' '.join(p['tags']),'queries':' '.join(p['queries'])}
  ft={k:terms(v) for k,v in fields.items()}
  docs.append({'capture_index':i+1,'listing_id':p.get('product_id'),'fields':ft,'source_title':p['title'],'intents':sorted(k for k,ws in INTENTS.items() if any(w in norm(' '.join(fields.values())) for w in ws))})
  listing_docs[p.get('product_id')].append(docs[-1])
 # Concept clusters from explicit synonym groups and multiword frequent phrases.
 evidence=defaultdict(lambda:{'listings':set(),'queries':Counter(),'tags':Counter(),'titles':Counter()})
 for doc,p in zip(docs,captures):
  for field in ('title','tags','queries'):
   source={'title':p['title'],'tags':' '.join(p['tags']),'queries':' '.join(p['queries'])}[field]
   for concept in set(doc['fields'][field]):
    e=evidence[concept]; e['listings'].add(doc['listing_id'])
    if field=='queries': e['queries'][concept]+=sum(1 for q in p['queries'] if concept in terms(q))
    elif field=='tags': e['tags'][concept]+=sum(1 for t in p['tags'] if concept in terms(t))
    else:e['titles'][concept]+=1
 clusters=[]
 for concept,e in sorted(evidence.items(),key=lambda x:(-len(x[1]['listings']),x[0])):
  if len(e['listings'])<2 or len(concept)<4 or concept in GENERIC: continue
  clusters.append({'concept':concept,'semantic_type':classify_concept(concept),'interpretability':'interpretable' if classify_concept(concept) in {'specific_concept','theme'} else 'descriptive_only','listings_count':len(e['listings']),'listing_ids':sorted(x for x in e['listings'] if x),'query_occurrences':sum(e['queries'].values()),'tag_occurrences':sum(e['tags'].values()),'title_occurrences':sum(e['titles'].values()),'confidence':'observed_recurrence','justification':'Recurrence is a sample observation; semantic type controls whether it is presented as a concept.'})
 # Composite tag candidates are only observed co-occurring bigrams from source phrases.
 candidates=Counter(); refs=defaultdict(set)
 for p in captures:
  for text in [p['title'],*p['tags']]:
   ws=[w for w in terms(text) if len(w)>2 and w not in GENERIC]
   for a,b in zip(ws,ws[1:]):
    phrase=f'{a} {b}'
    if len(phrase)<=20 and len(a)>3 and len(b)>3:
     candidates[phrase]+=1; refs[phrase].add(p.get('product_id'))
 composites=[{'tag':k,'evidence_occurrences':v,'listing_ids':sorted(i for i in refs[k] if i),'length':len(k),'status':'candidate','reason':'Observed adjacent concepts; validate naturalness and platform rules manually.'} for k,v in candidates.most_common(30) if v>=2 and len(refs[k])>=2]
 opportunities=[]
 # Require a specific co-occurring concept in title/tags and related queries across >=2 listings.
 for c in clusters:
  concept=c['concept']; related=[]; tag_hits=[]
  for p in captures:
   if any(concept in terms(t) for t in p['tags']): tag_hits.extend((p['product_id'],t) for t in p['tags'] if concept in terms(t))
   related.extend((p['product_id'],q) for q in p['queries'] if concept in terms(q))
  ids=sorted(set(x[0] for x in tag_hits)&set(x[0] for x in related))
  if concept not in PRODUCT_CONCEPTS or len(ids)<2: continue
  opportunities.append({'concept':concept,'description':f'Observed product/theme concept around {concept}; this is a research lead, not a validated market opportunity.','type':'hypothesis','listing_ids':ids,'queries':sorted(set(q for _,q in related))[:12],'tags':sorted(set(t for _,t in tag_hits)),'differentiation':'Potentially distinct theme within this sample only; creative and commercial differentiation are unverified.','justification':'The same specific theme appears in explicit tags and associated queries for multiple unique listings.','confidence':'low_observed_association','next_validation':'Review source listings and independently validate audience, rights, and demand before product selection.','evidence':c,'limitations':['Sample only; association counts are not demand, sales, or profitability.'],'missing':['Search volume','sales','conversion','cost and margin data']})
 opportunities=opportunities[:8]
 return {'version':'vision-analytics-0.2','capture_count':len(captures),'unique_listing_count':len(listing_docs),'docs':docs,'clusters':clusters,'composite_tags':composites,'opportunities':opportunities,'opportunity_result':'insufficient_evidence' if not opportunities else 'hypotheses_for_manual_validation','limitations':['Sample is user-provided and not market-representative.','Click Queries are associations, not search volume or clicks.','No sales, conversion, costs, or margin data provided.'],'methodology':{'normalization':'casefold and punctuation normalization; original terms remain in captures','synonym_map':SYNONYMS,'stopwords':sorted(STOP),'confidence':'observed recurrence; no demand scoring'}}

def consolidated_markdown(report,captures,investigation_name='Investigación',investigation_id='No disponible'):
 import hashlib,datetime
 generated=datetime.datetime.now(datetime.timezone.utc).isoformat()
 lines=['# Informe consolidado de investigación','',f'- Investigación: {investigation_name}',f'- ID: {investigation_id}',f'- Generado UTC: {generated}',f'- Motor analítico: {report.get("version","desconocido")}','','## 1. Identificación y ficha','',f"Capturas: {len(captures)}. Listings con ID: {len({p.get('product_id') for p in captures if p.get('product_id')})}.",'','## 2. Resumen ejecutivo y alcance','', 'Este informe consolida únicamente los campos capturados por Vision. Click Queries son asociaciones con listings, no volumen de búsqueda, clics, ventas ni demanda. Badges son señales de presentación observadas y no métricas comerciales. No se dispone de ventas, conversiones, costos, márgenes o tamaño de mercado.','', '## 3. Inventario de listings','', '| ID | Título | URL | Precio actual USD | Precio original USD | Descuento mostrado |','|---|---|---|---:|---:|---:|']
 for p in captures: lines.append(f"| {p.get('product_id') or 'No disponible'} | {p.get('title') or 'No disponible'} | {p.get('url') or 'No disponible'} | {p.get('current','No disponible')} | {p.get('original','No disponible')} | {p.get('discount_shown','No disponible')}% |")
 lines += ['', '## 4. Comparativa de productos y precios observados','', 'Los valores de precio son observaciones declaradas en la captura; moneda USD según declaración de origen. Descuento calculado = (1 − actual/original) × 100; el mostrado se conserva por separado.']
 lines += ['', '## 5. Evidencia individual por listing']
 for i,p in enumerate(captures,1):
  digest=hashlib.sha256(p.get('raw_block','').encode()).hexdigest() if p.get('raw_block') else 'No disponible'
  qnorm=[norm(q) for q in p.get('queries',[])]
  lines += ['',f"### {i}. {p.get('title') or 'Título no disponible'}",'',f"- ID: {p.get('product_id') or 'No disponible'}",f"- URL: {p.get('url') or 'No disponible'}",f"- Badge observado: {p.get('badge') or 'No disponible'}",f"- Queries: declaradas {p.get('queries_declared') if p.get('queries_declared') is not None else 'No disponible'}; ocurrencias extraídas {len(p.get('queries',[]))}; frases exactas únicas {len(set(p.get('queries',[])))}; formas normalizadas únicas {len(set(qnorm))}; vacías extraídas {sum(not q.strip() for q in p.get('queries',[]))}.",f"- Tags: declarados {p.get('tags_declared') if p.get('tags_declared') is not None else 'No disponible'}; extraídos {len(p.get('tags',[]))}.",f"- Precio actual USD: {p.get('current','No disponible')}; original USD: {p.get('original','No disponible')}; descuento mostrado: {p.get('discount_shown','No disponible')}%; calculado: {p.get('discount_calculated','No disponible')}%",f"- Hash de bloque Raw: `{digest}`",'- Queries originales (cada ocurrencia conservada, sin completar el conteo declarado):']
  lines += [f"  - {json.dumps(q,ensure_ascii=False)}" for q in p.get('queries',[])] or ['  - No disponible']
  lines += ['- Tags originales:']+[f"  - {json.dumps(t,ensure_ascii=False)}" for t in p.get('tags',[])] or ['  - No disponible']
  if p.get('warnings'): lines += ['- Advertencias: '+', '.join(p['warnings'])]
 lines += ['', '## 6. Coincidencias y diferencias entre listings','']
 from persistence import compare
 if len(captures)>1:
  for i,a in enumerate(captures):
   for b in captures[i+1:]:
    c=compare(a,b); lines.append(f"- {a.get('product_id')} ↔ {b.get('product_id')}: título literal compartido={c['title']['exact_shared']}; términos de título normalizados compartidos={c['title']['normalized_shared']}; tags literales compartidos={c['tags']['exact_shared']}; tags normalizados compartidos={c['tags']['normalized_shared']}; queries literales compartidas={c['queries']['exact_shared']}; queries normalizadas compartidas={c['queries']['normalized_shared']}; precio actual observado {a.get('current','No disponible')} vs {b.get('current','No disponible')} USD; descuentos calculados {a.get('discount_calculated','No disponible')}% vs {b.get('discount_calculated','No disponible')}%.")
 else: lines.append('Comparación insuficiente: se requiere más de un listing.')
 lines += ['', '## 7. Análisis semántico','']
 for typ,label in [('specific_concept','Conceptos específicos'),('theme','Temáticas'),('descriptive_attribute','Atributos descriptivos'),('generic_term','Términos genéricos'),('ambiguous_fragment','Fragmentos ambiguos')]:
  vals=[c for c in report.get('clusters',[]) if c.get('semantic_type')==typ]
  if vals: lines += [f'### {label}']+[f"- {c['concept']} — {c['listings_count']} listings; trazas {', '.join(c['listing_ids'])}; solo recurrencia observada." for c in vals]
 lines += ['', '## 8. Hipótesis y candidatos de investigación','']
 if report.get('opportunities'):
  for o in report['opportunities']:
   lines += [f"### {o['concept']}",f"- Tipo: hipótesis; confianza: {o.get('confidence','No disponible')}",f"- Evidencia: listings {', '.join(o.get('listing_ids',[]))}; queries: {', '.join(json.dumps(q,ensure_ascii=False) for q in o.get('queries',[]))}; tags: {', '.join(json.dumps(t,ensure_ascii=False) for t in o.get('tags',[]))}",f"- Justificación: {o.get('justification','No disponible')}",f"- Limitaciones: {'; '.join(o.get('limitations',[]))}",f"- Siguiente validación: {o.get('next_validation','No disponible')}"]
 else: lines.append('Insufficient evidence para proponer hipótesis respaldadas.')
 lines += ['', '## 9. Calidad y limitaciones de los datos','']
 lines += [f"- Queries declaradas: {sum(p.get('queries_declared') or 0 for p in captures)}; ocurrencias extraídas: {sum(len(p.get('queries',[])) for p in captures)}; discrepancia: diferencia de unidad/contenido visible, no corregida ni completada.",f"- Queries duplicadas exactas: {sum(p.get('query_duplicates',0) for p in captures)} ocurrencias redundantes; conservadas en evidencia individual.",f"- Queries vacías extraídas: {sum(not q.strip() for p in captures for q in p.get('queries',[]))}; toda entrada vacía observada en la captura se preservaría como ocurrencia.",f"- Tags declarados: {sum(p.get('tags_declared') or 0 for p in captures)}; extraídos: {sum(len(p.get('tags',[])) for p in captures)}.",f"- Capturas con advertencias: {sum(bool(p.get('warnings')) for p in captures)}."]+[f'- Limitación: {x}' for x in report.get('limitations',[])]
 lines += ['', '## 10. Trazabilidad y procedencia','',f"El análisis deriva de {len(captures)} capturas persistidas. Cada bloque conservó un hash SHA-256 cuando el Raw está disponible. Motor/version: {report.get('version','No disponible')}. Los términos normalizados y relaciones semánticas son derivados; los textos de queries y tags anteriores son valores originales."]
 return '\n'.join(lines)+'\n'

def export_all(report, captures, outdir, investigation_name='Investigación', investigation_id='No disponible'):
 from pathlib import Path
 from openpyxl import Workbook
 outdir=Path(outdir); outdir.mkdir(parents=True,exist_ok=True)
 (outdir/'analysis.json').write_text(json.dumps({'analysis':report,'captures':captures},ensure_ascii=False,indent=2),encoding='utf-8')
 md=['# Vision research analysis','',f"Captures: {report['capture_count']} | Unique listings: {report['unique_listing_count']}",'','## Limitations',*['- '+x for x in report['limitations']],'','## Semantic clusters']
 md += [f"- **{c['concept']}** — {c['listings_count']} listings; {c['query_occurrences']} associated query occurrences; {c['tag_occurrences']} tags." for c in report['clusters']]
 if report['composite_tags']: md += ['', '## Composite tag candidates']+[f"- `{x['tag']}` ({x['evidence_occurrences']} observed occurrences; {len(x['listing_ids'])} listings): {x['reason']}" for x in report['composite_tags']]
 if report['opportunities']: md += ['', '## Product opportunity hypotheses']+[f"- **{x['concept']}** — supported by {len(x['listing_ids'])} listings. Hypothesis only; no demand or profitability claim." for x in report['opportunities']]
 (outdir/'analysis.md').write_text('\n'.join(md),encoding='utf-8')
 (outdir/'consolidated-research.md').write_text(consolidated_markdown(report,captures,investigation_name,investigation_id),encoding='utf-8')
 wb=Workbook(); ws=wb.active; ws.title='Summary'; ws.append(['Metric','Value']); ws.append(['Captures',report['capture_count']]);ws.append(['Unique listings',report['unique_listing_count']]);
 for title,rows,headers in [('Clusters',report['clusters'],['concept','listings_count','query_occurrences','tag_occurrences']),('Tag candidates',report['composite_tags'],['tag','evidence_occurrences','length','status']),('Opportunities',report['opportunities'],['concept','type','query_occurrences','tag_occurrences'])]:
  if not rows: continue
  sh=wb.create_sheet(title);sh.append(headers)
  for row in rows: sh.append([row.get(h) for h in headers])
 wb.save(outdir/'analysis.xlsx')
 with zipfile.ZipFile(outdir/'vision-package.zip','w',zipfile.ZIP_DEFLATED) as z:
  for name in ('analysis.json','analysis.md','consolidated-research.md','analysis.xlsx'):z.write(outdir/name,name)
 return [outdir/x for x in ('analysis.md','consolidated-research.md','analysis.json','analysis.xlsx','vision-package.zip')]
