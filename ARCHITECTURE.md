# Arquitectura

Aplicación local monolítica modular: Streamlit como interfaz, SQLite con migraciones como persistencia, Python para importación y análisis determinista, exportación Markdown/JSON/XLSX/ZIP. Capas independientes: `raw` (inmutable), `normalized` (capturas interpretadas) y `analytical` (derivados regenerables). Tailwind CSS para estilos de interfaz.

La entidad producto se identifica por ID URL; cada captura permanece independiente y enlaza a la investigación y entidad de producto. Todo resultado analítico guarda versión y referencias de evidencia.
