# Investigación OSS (Fase 0)

| Proyecto | Licencia | Uso previsto | Decisión |
|---|---|---|---|
| Streamlit | Apache-2.0 | Interfaz local | Seleccionado por integración Python/local sencilla; revisar versión fijada. |
| SQLite | Dominio público | Persistencia transaccional local | Seleccionado, incluido en Python. |
| openpyxl | MIT | XLSX | Candidato para exportación. |
| Tailwind CSS | MIT | Estilos UI | Requisito; CDN en prototipo, empaquetar localmente antes de desconectar red. |
| pytest | MIT | QA | Desarrollo. |

No se integra NLP estadístico en MVP: la muestra carece de corpus/volumen y las equivalencias automáticas podrían inventar relaciones. A evaluar más adelante: spaCy (MIT) y scikit-learn (BSD-3-Clause), tras comprobar compatibilidad y valor sobre fixtures controlados. Licencias y versiones deben revisarse contra documentación oficial al fijar dependencias.
