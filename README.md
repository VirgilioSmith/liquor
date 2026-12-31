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
