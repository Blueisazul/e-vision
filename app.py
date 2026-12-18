from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import streamlit as st
from vision_core import parse_block as parse_real_block, split_records as split_real_records
from analytics import analyze, export_all
from persistence import migrate,run_analysis,latest_analysis,compare

DB = Path(__file__).parent / "vision.sqlite3"
migrate(DB)


def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.executescript("""
    CREATE TABLE IF NOT EXISTS investigations(id INTEGER PRIMARY KEY, name TEXT NOT NULL, created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS raw_imports(id INTEGER PRIMARY KEY, investigation_id INTEGER NOT NULL REFERENCES investigations(id), raw_text TEXT NOT NULL, sha256 TEXT NOT NULL, imported_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS listings(id INTEGER PRIMARY KEY, product_id TEXT UNIQUE, url TEXT);
    CREATE TABLE IF NOT EXISTS captures(id INTEGER PRIMARY KEY, investigation_id INTEGER NOT NULL REFERENCES investigations(id), raw_id INTEGER NOT NULL REFERENCES raw_imports(id), listing_id INTEGER REFERENCES listings(id), payload TEXT NOT NULL);
    """)
    return con


def split_records(text):
    return [p.strip() for p in re.split(r"(?m)^\s*---\s*$", text) if p.strip()]


def parse_block(block):
    return parse_real_block(block)
    lines = [x.strip() for x in block.splitlines() if x.strip()]
    result = {"title": "", "url": "", "badge": "", "queries": [], "queries_declared": None,
              "tags": [], "tags_declared": None, "current": None, "original": None, "discount_shown": None,
              "warnings": []}
    section = "title"
    for line in lines:
        low = line.lower()
        if low.startswith(("### título", "### titulo", "title")):
            section = "title"
            if "popular" in low or "bestseller" in low: result["badge"] = line
            continue
        if low.startswith(("### url", "url")): section = "url"; continue
        if "click queries" in low: section = "queries"; m = re.search(r"\((\d+)\)", line); result["queries_declared"] = int(m.group(1)) if m else None; continue
        if low.startswith(("### tags", "tags")): section = "tags"; m = re.search(r"\((\d+)\)", line); result["tags_declared"] = int(m.group(1)) if m else None; continue
        if low.startswith(("### precio", "price")): section = "price"; continue
        if section == "url" and line.startswith("http"): result["url"] = line
        elif section == "title" and not result["title"]: result["title"] = re.sub(r"^#+\s*", "", line)
        elif section in ("queries", "tags"):
            vals = re.findall(r'"([^"\n]+)"', line)
            if not vals and "," not in line: vals = [line]
            result[section].extend(v.strip() for v in vals if v.strip())
        elif section == "price":
            m = re.search(r"(PRECIO ACTUAL|CURRENT PRICE)\s*:\s*USD\s*([\d.]+)", line, re.I)
            if m: result["current"] = float(m.group(2))
            m = re.search(r"(PRECIO ORIGINAL|ORIGINAL PRICE)\s*:\s*USD\s*([\d.]+)", line, re.I)
            if m: result["original"] = float(m.group(2))
            m = re.search(r"(?:DESCUENTO MOSTRADO|DISCOUNT SHOWN)\s*:\s*(\d+(?:\.\d+)?)\s*%", line, re.I)
            if m: result["discount_shown"] = float(m.group(1))
    if result["queries_declared"] is not None and result["queries_declared"] != len(result["queries"]): result["warnings"].append("El conteo declarado y el número de consultas extraídas difieren; no se completan consultas ausentes.")
    if result["tags_declared"] is not None and result["tags_declared"] != len(result["tags"]): result["warnings"].append("El conteo declarado y el número de tags extraídos difieren.")
    if result["current"] is not None and result["original"] and result["original"] > 0:
        result["discount_calculated"] = round((1-result["current"]/result["original"])*100, 2)
        if result["discount_shown"] is not None and abs(result["discount_calculated"]-result["discount_shown"]) > 1: result["warnings"].append("El descuento calculado difiere del mostrado.")
    m = re.search(r"/listing/(\d+)", result["url"])
    result["product_id"] = m.group(1) if m else None
    result["queries_normalized"] = [re.sub(r"\s+", " ", q.casefold()).strip() for q in result["queries"]]
    return result


st.set_page_config(page_title="Vision", layout="wide")
TAILWIND=Path(__file__).parent/'static'/'tailwind.css'
if TAILWIND.exists():
    st.html(f"<style>{TAILWIND.read_text(encoding='utf-8')}</style>")
st.html("<div class='mx-auto max-w-6xl rounded-xl border border-vision-border bg-white p-4 text-vision-ink shadow-sm'><span class='font-semibold text-vision-accent'>Vision</span><span class='ml-2 text-sm text-vision-muted'>Local research workspace · Evidence-linked analysis</span></div>")
st.title("Vision")
st.caption("Análisis descriptivo de investigaciones de productos. La muestra no demuestra demanda, ventas ni rentabilidad.")
tab_new, tab_history = st.tabs(["Nueva investigación", "Investigaciones"])
with tab_new:
    name = st.text_input("Nombre de la investigación")
    pasted = st.text_area("Pega uno o varios bloques separados por ---", height=280)
    file = st.file_uploader("O importa un archivo de texto", type=["txt", "md", "csv"])
    source = file.getvalue().decode("utf-8-sig", errors="replace") if file else pasted
    if source:
        parsed = [parse_block(b) for b in split_records(source)]
        st.write(f"Capturas detectadas: **{len(parsed)}**")
        st.dataframe([{"Título": p["title"], "ID producto": p["product_id"], "Consultas extraídas": len(p["queries"]), "Tags": len(p["tags"]), "Avisos": len(p["warnings"])} for p in parsed], use_container_width=True)
        with st.expander("Vista previa y advertencias"):
            for i, p in enumerate(parsed, 1): st.write(i, p["warnings"] or "Sin discrepancias detectadas")
        if st.button("Guardar y analizar", type="primary", disabled=not name.strip()):
            con = db()
            now = datetime.now(timezone.utc).isoformat()
            cur = con.execute("INSERT INTO investigations(name,created_at) VALUES(?,?)", (name.strip(), now)); iid = cur.lastrowid
            h = hashlib.sha256(source.encode()).hexdigest()
            rawid = con.execute("INSERT INTO raw_imports(investigation_id,raw_text,sha256,imported_at) VALUES(?,?,?,?)", (iid, source, h, now)).lastrowid
            for p in parsed:
                lid = None
                if p["product_id"]:
                    con.execute("INSERT OR IGNORE INTO listings(product_id,url) VALUES(?,?)", (p["product_id"], p["url"]))
                    lid = con.execute("SELECT id FROM listings WHERE product_id=?", (p["product_id"],)).fetchone()[0]
                con.execute("INSERT INTO captures(investigation_id,raw_id,listing_id,payload) VALUES(?,?,?,?)", (iid, rawid, lid, json.dumps(p, ensure_ascii=False)))
            con.commit(); con.close(); st.success("Investigación guardada. Raw conserva el texto original y cada captura queda registrada.")
with tab_history:
    con = db()
    rows = con.execute("SELECT i.id,i.name,i.created_at,COUNT(c.id) captures FROM investigations i LEFT JOIN captures c ON c.investigation_id=i.id GROUP BY i.id ORDER BY i.id DESC").fetchall()
    con.close()
    for row in rows:
        with st.expander(f"{row['name']} · {row['captures']} capturas · {row['created_at']}"):
            con = db(); caps = con.execute("SELECT payload FROM captures WHERE investigation_id=?", (row["id"],)).fetchall(); con.close()
            items = [json.loads(c["payload"]) for c in caps]
            st.metric("Productos únicos identificados", len({p['product_id'] for p in items if p['product_id']}))
            st.write("Consultas observadas (asociaciones, no volumen)", sum(len(p['queries']) for p in items))
            st.write("Tags observados", sum(len(p['tags']) for p in items))
            if st.button("Ejecutar / repetir análisis", key=f"analyze-{row['id']}"):
                saved=run_analysis(DB,row['id']); st.session_state[f"analysis-{row['id']}"]=saved['payload']; st.success(f"Análisis persistido · {saved['engine_version']} · {saved['created_at']}")
            saved=latest_analysis(DB,row['id'])
            report=st.session_state.get(f"analysis-{row['id']}") or (saved['payload'] if saved else None)
            if report:
                tabs=st.tabs(["Resumen","Listings","Clusters y keywords","Tags compuestos","Oportunidades","Precios","Exportar"])
                with tabs[0]:
                    st.metric("Clusters con evidencia",len(report['clusters'])); st.metric("Hipótesis",len(report['opportunities']))
                    st.info(report['opportunity_result'].replace('_',' ').capitalize())
                    st.caption('Las asociaciones de queries no representan volumen ni demanda.')
                with tabs[1]:
                    st.dataframe([{'ID':p['product_id'],'Título':p['title'],'Queries':len(p['queries']),'Tags':len(p['tags'])} for p in items],use_container_width=True)
                    selected=st.selectbox('Listing',range(len(items)),format_func=lambda i:items[i]['title'],key=f'listing-{row["id"]}')
                    st.json(items[selected])
                    if len(items)>1:
                        pair=st.selectbox('Comparar con listing', [i for i in range(len(items)) if i!=selected],format_func=lambda i:items[i]['title'],key=f'compare-{row["id"]}')
                        st.json(compare(items[selected],items[pair]))
                with tabs[2]: st.dataframe(report['clusters'],use_container_width=True)
                with tabs[3]: st.dataframe(report['composite_tags'],use_container_width=True)
                with tabs[4]: st.dataframe(report['opportunities'],use_container_width=True)
                with tabs[5]: st.dataframe([{'ID':p['product_id'],'Actual USD':p['current'],'Original USD':p['original'],'Descuento mostrado %':p['discount_shown'],'Calculado %':p.get('discount_calculated')} for p in items],use_container_width=True)
                with tabs[6]:
                    paths=export_all(report,items,Path('exports')/f"research-{row['id']}",row['name'],row['id'])
                    for path in paths: st.download_button(path.name,path.read_bytes(),file_name=path.name,key=f"dl-{row['id']}-{path.name}")
