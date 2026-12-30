# Liquor · Inteligencia empresarial

Primera fase: inventario de tablas y extracción autorizada de una copia Firebird de eleventa. No se utiliza Supabase todavía.

## Repositorios
- **liquor (este repositorio público):** interfaz HTML y código sin secretos.
- **liquor-data (privado, pendiente):** respaldo, ejecución GitHub Actions, artefactos privados y configuración.

**No subir PDVDATA.fdb, resultados ni credenciales al repositorio público.** Un archivo agregado por error puede permanecer en el historial Git; .gitignore no es una barrera de seguridad para las cargas web.

## Explorador
Abrir index.html desde Pages y seleccionar el JSON generado por el extractor. Los datos quedan en memoria del navegador y no se transmiten ni se almacenan en Pages. Se pueden revisar tablas, columnas, relaciones y filas extraídas, filtrar y exportar a CSV.

## Extractor
La primera ejecución solo descubre metadatos. Identificar primero el ODS del respaldo, instalar un Firebird compatible en GitHub Actions y configurar un usuario autorizado para leer una copia aislada. Variables: FIREBIRD_DSN, FIREBIRD_USER, FIREBIRD_PASSWORD, FIREBIRD_CHARSET (UTF8 por defecto), FIREBIRD_DRIVER (modern o legacy según compatibilidad).
```
python extractor/extract.py --output output/extraction.json
```
Para registros, añadir --allowlist con JSON privado que mapea cada tabla a las columnas autorizadas. V1 no exporta BLOBs; valida conteos y conserva números decimales como texto exacto. El JSON puede resultar grande; el tamaño real determinará si debe dividirse por tablas. No ejecutar contra el archivo activo del POS.

## Estado
Interfaz y extractor inicial preparados; automatización privada pendiente de identificar el archivo real y su motor compatible. No hay datos reales ni indicadores inventados.
