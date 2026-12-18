from __future__ import annotations
import hashlib, json, re, sqlite3
from pathlib import Path

def read_source(path: Path) -> str:
    return path.read_bytes().decode('utf-8-sig')

def split_records(text: str) -> list[str]:
    return [part.strip() for part in re.split(r'(?m)^\s*---\s*$', text) if part.strip()]

def _quoted_items(text: str) -> list[str]:
    return re.findall(r'"((?:[^"\\]|\\.)*)"', text)

def parse_block(block: str) -> dict:
    out = dict(title='', url='', badge='', queries=[], queries_declared=None,
               tags=[], tags_declared=None, current=None, original=None,
               discount_shown=None, warnings=[], raw_block=block)
    section=''
    for raw in block.splitlines():
        line=raw.strip(); low=line.casefold()
        if not line: continue
        # Accept plain and Markdown labels; compare accent-insensitively without rewriting raw input.
        label=re.sub(r'[^a-z ]','',low.translate(str.maketrans('íáéóú','iaeou'))).strip()
        title_header=re.match(r'^\s*(?:#+\s*)?T[IÍ]TULO\s*\(([^)]*)\)\s*:\s*(.*)$',line,re.I)
        if title_header or re.match(r'^\s*(?:#+\s*)?T[IÍ]TULO\s*:\s*',line,re.I):
            section='title'
            if title_header:
                out['badge']=title_header.group(1).strip()
                out['title']=title_header.group(2).strip()
            else:
                out['title']=re.sub(r'^\s*(?:#+\s*)?T[IÍ]TULO\s*:\s*','',line,flags=re.I).strip()
            continue
        if label == 'url': section='url'; continue
        if 'click queries' in low:
            section='queries'; m=re.search(r'\((\d+)\)',line); out['queries_declared']=int(m.group(1)) if m else None; continue
        if re.match(r'^tags\b', label):
            section='tags'; m=re.search(r'\((\d+)\)',line); out['tags_declared']=int(m.group(1)) if m else None; continue
        if re.match(r'^precio\b', label) or label == 'price': section='price'; continue
        if section=='title' and not out['title']: out['title']=line
        elif section=='url' and line.startswith(('http://','https://')): out['url']=line
        elif section in ('queries','tags'): out[section].extend(_quoted_items(line))
    # Extract price fields independently of section markers and their ordering.
    for key, pat in [('current',r'(?:PRECIO\s+ACTUAL|CURRENT\s+PRICE)\s*:\s*(USD|US\$)\s*([\d,.]+)'),('original',r'(?:PRECIO\s+ORIGINAL|ORIGINAL\s+PRICE)\s*:\s*(USD|US\$)\s*([\d,.]+)'),('discount_shown',r'(?:DESCUENTO\s+MOSTRADO|DISCOUNT\s+SHOWN)\s*:\s*([\d,.]+)\s*%')]:
        m=re.search(pat,block,re.I)
        if m:
            if key=='discount_shown': out[key]=float(m.group(1).replace(',',''))
            else: out[key]=float(m.group(2).replace(',','')); out[key+'_currency']='USD'
    m=re.search(r'/listing/(\d+)',out['url']); out['product_id']=m.group(1) if m else None
    out['query_duplicates']=len(out['queries'])-len(set(out['queries']))
    out['query_unique_exact']=len(set(out['queries']))
    out['tag_duplicates']=len(out['tags'])-len(set(out['tags']))
    if out['queries_declared'] is not None and out['queries_declared'] != len(out['queries']): out['warnings'].append('query_count_mismatch')
    if out['tags_declared'] is not None and out['tags_declared'] != len(out['tags']): out['warnings'].append('tag_count_mismatch')
    if out['current'] is not None and out['original'] and out['original']>0:
        out['discount_calculated']=round((1-out['current']/out['original'])*100,2)
        if out['discount_shown'] is not None and abs(out['discount_calculated']-out['discount_shown'])>1: out['warnings'].append('discount_mismatch')
    out['queries_normalized']=[re.sub(r'\s+',' ',q.casefold()).strip() for q in out['queries']]
    out['query_unique_normalized']=len(set(out['queries_normalized']))
    return out
