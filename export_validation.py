import json,zipfile
from pathlib import Path
from openpyxl import load_workbook

def validate_exports(directory, report, captures):
 d=Path(directory); issues=[]
 data=json.loads((d/'analysis.json').read_text(encoding='utf-8'))
 if data['analysis']!=report: issues.append('JSON analytics differ')
 if len(data['captures'])!=len(captures): issues.append('JSON capture count differs')
 for i,(a,b) in enumerate(zip(data['captures'],captures)):
  if a!=b: issues.append(f'JSON capture payload differs at {i}')
 md=(d/'analysis.md').read_text(encoding='utf-8')
 consolidated=(d/'consolidated-research.md').read_text(encoding='utf-8')
 if f"Captures: {report['capture_count']}" not in md: issues.append('Markdown capture count differs')
 if 'Limitations' not in md: issues.append('Markdown limitations missing')
 for section in ('Identificación y ficha','Inventario de listings','Evidencia individual por listing','Análisis semántico','Hipótesis y candidatos','Trazabilidad y procedencia'):
  if section not in consolidated: issues.append('Consolidated report section missing: '+section)
 for capture in captures:
  if capture.get('title') and capture['title'] not in consolidated: issues.append('Consolidated report listing missing: '+capture['title'])
 for c in report['clusters']:
  if c['concept'] not in md: issues.append('Markdown cluster missing: '+c['concept'])
 wb=load_workbook(d/'analysis.xlsx',read_only=True,data_only=True)
 if wb['Summary']['B2'].value!=report['capture_count']:issues.append('XLSX capture count differs')
 if wb['Summary']['B3'].value!=report['unique_listing_count']:issues.append('XLSX unique count differs')
 expected={'Clusters':('concept',report['clusters']),'Tag candidates':('tag',report['composite_tags']),'Opportunities':('concept',report['opportunities'])}
 for sheet,(key,rows) in expected.items():
  if rows:
   if sheet not in wb.sheetnames:issues.append('XLSX sheet missing '+sheet);continue
   actual=[r[0] for r in wb[sheet].iter_rows(min_row=2,values_only=True)]
   if actual!=[r[key] for r in rows]:issues.append('XLSX content differs '+sheet)
  elif sheet in wb.sheetnames:issues.append('Unexpected empty XLSX sheet '+sheet)
 wb.close()
 with zipfile.ZipFile(d/'vision-package.zip') as z:
  if set(z.namelist())!={'analysis.json','analysis.md','consolidated-research.md','analysis.xlsx'}:issues.append('ZIP members differ')
  if z.testzip() is not None:issues.append('ZIP CRC failure')
  for name in z.namelist():
   if z.read(name)!=(d/name).read_bytes():issues.append('ZIP payload differs '+name)
 return issues
