# Liquor · Inteligencia empresarial

Primera fase: extracción de Firebird/eleventa desde GitHub Actions sin Supabase.

**Aviso: este repositorio es público. El respaldo comprimido y los resultados publicados no están cifrados. No depositar información no autorizada para acceso público.**

## Entrada automática
- La copia inicial PDVDATA.FDB está comprimida en 15 partes; entrada/manifest.json verifica sus hashes e integridad.
- Para una actualización, abrir el explorador en GitHub Pages y pulsar **Preparar respaldo**. Seleccionar una copia válida FDB, comprimir y subir el archivo PDVDATA.FDB.gz a entrada/.
- También se admite un archivo PDVDATA.FDB completo, sujeto a los límites de GitHub.
- El workflow Extraer Firebird Liquor se activa al actualizar entrada/ y también permite ejecución manual.
- El runner Windows utiliza Firebird Embedded 2.5.9 aislado, Python FDB y una copia temporal. No se instala software en el POS.
- Primera extracción: solo metadatos de tablas, campos y relaciones; no se publican resultados de filas comerciales hasta revisar los campos.
- El resultado validado data/latest.json se publica en main y el explorador lo carga automáticamente.
- El proceso no necesita GitHub Secrets ni Supabase.

Firebird 2.5 está fuera de soporte; se usa únicamente en el runner temporal para leer ODS 11.0. No se utiliza como servidor operativo.
