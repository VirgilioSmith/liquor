# Liquor · Inteligencia empresarial

Primera fase: inventario de tablas y extracción autorizada de Firebird/eleventa. No se utiliza Supabase.

El repositorio y GitHub Pages son públicos. La carpeta entrada/ contiene únicamente un respaldo comprimido y cifrado con AES-256-GCM; no contiene la clave. Los datos en claro nunca deben ingresar a Git, logs, artifacts públicos ni Pages.

## Respaldo inicial
- PDVDATA.FDB: 32.7 MiB, ODS 11.0.
- entrada/manifest.json: índice e integridad de las partes cifradas.
- entrada/part-*.aes: partes binarias, reconstruidas en orden.
- La clave de cifrado se conserva separada del repositorio. Configurar como Actions Secret LIQUOR_BACKUP_KEY (Base64).

## Procesamiento
En el runner temporal, con Python y cryptography instalados:
```
python extractor/decrypt_backup.py --input entrada/manifest.json --output /tmp/liquor/PDVDATA.FDB
```
La clave se inyecta exclusivamente como variable de entorno LIQUOR_BACKUP_KEY. No imprimirla. El script valida la autenticidad y el encabezado del respaldo. Borrar el archivo en claro al terminar, incluso ante errores.

La extracción SQL depende de un motor Firebird compatible con ODS 11.0. Primero se obtiene el esquema; posteriormente los registros autorizados. El extractor usa transacción de solo lectura. Las tablas y columnas a extraer se definen en una lista autorizada privada.

## Explorador HTML
Abrir index.html desde Pages y seleccionar el JSON de extracción autorizado. Los datos quedan en memoria del navegador, no en Pages. El despliegue de los resultados deberá conservar su cifrado.

## Estado
Respaldo inicial protegido y código de procesamiento preparado. Pendiente: configurar la clave como secret, probar el motor Firebird compatible y ejecutar la extracción real.

## Automatización en GitHub Actions

1. Configurar el secreto `LIQUOR_BACKUP_KEY` (una sola vez) y limitar quién puede editar workflows.
2. Ejecutar manualmente el workflow **Extraer Firebird Liquor** desde Actions para el respaldo inicial.
3. El workflow utiliza un runner temporal Windows, Firebird Embedded 2.5.9 y FDB. El motor legacy queda aislado; no se expone a conexiones de red ni se instala en el POS.
4. Se publica exclusivamente `data/latest.json.aes` si toda la extracción termina bien. No se publica JSON sin cifrado.
5. En Pages, seleccionar **Abrir última extracción** e introducir la clave. La aplicación recupera el resultado cifrado directamente desde la rama main y lo descifra en memoria.
6. Para un respaldo posterior, pulsar **Preparar respaldo**, seleccionar la copia FDB y la clave. Subir el archivo cifrado `PDVDATA.FDB.gz.aes` a `entrada/` mediante GitHub; el push inicia el workflow automáticamente.

La primera extracción es de esquema, no contiene filas comerciales. La lista autorizada para filas se definirá después de revisar las tablas. La clave no se incluye en URLs, archivos de GitHub ni JavaScript. El motor Firebird 2.5 está fuera de soporte y su compatibilidad real con esta base debe confirmarse en la primera ejecución; no se debe usar como servidor operativo.
