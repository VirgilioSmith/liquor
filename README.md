# Liquor · Inteligencia empresarial

Primera fase: extracción de Firebird/eleventa desde GitHub Actions sin Supabase.

**Aviso: este repositorio es público. El respaldo comprimido y los resultados publicados no están cifrados. No depositar información no autorizada para acceso público.**

## Cómo actualizar los datos
1. Copiar el respaldo `.FDB` tal como sale del sistema: no hay que comprimirlo ni renombrarlo.
2. Con **GitHub Desktop**, ponerlo en la carpeta `entrada/`, pulsar **Commit** y luego **Push**. (La subida desde la página web de GitHub solo admite hasta 25 MB y el respaldo pesa más.)
3. Nada más. El workflow **Extraer Firebird Liquor** lee el respaldo subido más recientemente, sin importar su nombre, publica los datos en `data/` y luego renueva los precios de mercado.
4. La página revisa cada 3 minutos y al volver a ella: toma los datos nuevos sin recargar. Suele tardar menos de 10 minutos.

El proceso usa Firebird Embedded 2.5.9 en un runner temporal de Windows; no se instala nada en el punto de venta ni se necesitan secretos. Si la extracción falla, la página conserva los datos anteriores y el error queda en la pestaña **Actions**.
