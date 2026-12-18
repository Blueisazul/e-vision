# Vision

Aplicación local para analizar investigaciones de productos y consultas de búsqueda. Separa datos originales, normalizados y resultados analíticos; no estima ventas, volumen de búsqueda ni rentabilidad.

## Inicio

Requiere Windows, Python 3.11+ y Node.js 20+. En PowerShell, desde este directorio:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
npm ci
npm run build:css
python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

Abre `http://127.0.0.1:8501`. La interfaz carga `static/tailwind.css` generado localmente; no consulta CDN.

## Respaldo local

Mantén `vision.sqlite3`, los archivos de entrada, respaldos y exportaciones en almacenamiento local privado. Para respaldar, ejecuta `backup_database('vision.sqlite3', 'backups/vision-backup.db')` desde Python. Valida el manifiesto SHA-256 y prueba la restauración únicamente a una ruta nueva mediante `restore_database(...)`; la función rechaza sobrescribir destinos existentes.

## Procedencia de datos

Vision procesa archivos y transcripciones que el usuario tiene autorización para utilizar. No contiene scraping, bots, evasión de controles ni recopilación automatizada de listings. La autorización para obtener datos y su uso posterior debe verificarse por separado; Vision solo analiza datos importados por el usuario.

El modo de operación recomendado es local en Windows con SQLite. No está preparado como servicio multiusuario o web público; SQLite y el almacenamiento privado son locales y no incorporan controles de despliegue/aislamiento para un servicio público.

## Estado

Ejecuta la suite con `python -m unittest -v`. Datos operativos, bases SQLite, exportaciones y `private-input/` deben permanecer fuera de Git. No publiques datos de investigación.
