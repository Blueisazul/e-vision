# Contrato de datos

Entrada en bloques separados por `---`: título/badge, URL, Click Queries, Tags y precios en USD. Se conserva el texto completo original y su hash SHA-256. El parser tolera variaciones de espacios, orden y capitalización; mantiene conteos declarados separados de los observados, consultas originales y truncamientos.

Click Queries representan asociaciones de consultas con listings, nunca volumen/clics/ventas. Tags no se mezclan con consultas ni conceptos inferidos. Descuento calculado = `(1 - precio_actual / precio_original) * 100`, solo si ambos precios son válidos y el original > 0. Moneda USD según declaración del usuario, sin conversión. Badge es atributo de presentación.
