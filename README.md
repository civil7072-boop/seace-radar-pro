# SEACE Maquinaria Radar Pro (nube, gratis, con botón)

Abres el enlace en tu celular, pulsas **Buscar ahora** y el sistema busca, lee las bases con IA y te avisa por Telegram. Si no lo pulsas, no busca nada.

## 0. Prueba el lector del SEACE en tu laptop (una vez)
1. `cd worker && pip install -r requirements.txt && playwright install chromium`
2. `python scraper.py "alquiler de volquete" Cusco`. Si falla, mira `worker/debug/error.png` y mándaselo a Claude.

## 0b. Probar las otras pestañas del SEACE (en `worker`)
- `py -3.12 scraper.py req "alquiler de volquete"`: Difusión de Requerimientos.
- `py -3.12 menores.py descubrir volquete`: Contratos Menores (es otra página del SEACE, más moderna).
- `py -3.12 inspeccionar.py`: lista los campos del formulario, por si el SEACE cambia su pantalla.
Si algo sale vacío o falla, mándame la salida y la captura de `debug`.

## 0c. Probar todo en tu laptop antes de la nube
1. En `worker`: `copy .env.example .env` y ábrelo con el Bloc de notas. Para estas pruebas solo hacen falta `GEMINI_API_KEY` y, si quieres avisos reales, `TELEGRAM_TOKEN` y `TELEGRAM_CHAT_ID`.
2. `py -3.12 probar_bases.py "ruta\al\archivo.pdf"`: la IA lee unas bases ya descargadas y muestra su análisis.
3. `py -3.12 probar_local.py sel`: corre el radar completo sin Supabase y guarda en `local_db.json`. Otras fuentes: `menores`, `req`. Los avisos salen en pantalla o en tu Telegram.

## 1. Supabase (base de datos y acceso)
1. Crea un proyecto en supabase.com (plan Free).
2. SQL Editor: pega `supabase/schema.sql` (si ya lo habías ejecutado antes de esta versión, pega solo `supabase/actualizacion_compras_menores.sql`), **cambia los dos correos** por el tuyo y el de tu amigo, y pulsa Run.
3. Authentication > Users > Add user: crea tu usuario y el de tu amigo (correo + contraseña, "Auto confirm").
4. Authentication > Sign In / Providers: apaga "Allow new users to sign up".
5. Project Settings > API: copia la **Project URL**, la clave **anon** y la clave **service_role**.
6. Edge Functions > Deploy a new function > Via Editor: nómbrala `buscar`, pega `supabase/functions/buscar/index.ts` y despliega. En Edge Functions > Secrets agrega `GITHUB_TOKEN` (paso 3.2) y `GITHUB_REPO` (`tu-usuario/nombre-del-repo`).

## 2. IA gratis y Telegram
- **Gemini:** en aistudio.google.com crea una API key. Tiene un plan gratis con límites que Google cambia, revísalos ahí.
- **Una segunda IA de respaldo:** Groq (console.groq.com) o Mistral (console.mistral.ai) tienen plan gratis con límites. Sirve cuando Gemini se queda sin cupo.
- **OpenAI:** su API es de pago por uso, no gratis. Ponla solo si tienes saldo, queda de último.
- El sistema prueba las IA en este orden: Gemini, Groq, Mistral, OpenRouter y OpenAI. Si una falla, usa la siguiente. Puedes cambiar el orden con la variable `IA_ORDEN` (Settings > Secrets and variables > Actions > Variables).
- **Telegram:** @BotFather crea el bot y te da el token. Escríbele a tu bot (tu amigo también) y abre `https://api.telegram.org/bot<TOKEN>/getUpdates` para ver cada chat ID.

## 3. GitHub
1. Crea un repositorio **público** y sube todo este contenido. **No subas** el archivo `.env`, ni `local_db.json`, ni las carpetas `debug` o `tmp_bases`: tienen tus claves y datos. El archivo `.gitignore` incluido las excluye si usas Git; si subes arrastrando archivos, déjalos fuera.
2. Settings > Developer settings > Personal access tokens > Fine-grained tokens: crea uno solo para este repositorio con el permiso **Actions: Read and write**. Ese es el `GITHUB_TOKEN` del paso 1.6. Dura como máximo 1 año: renuévalo.
3. Settings > Secrets and variables > Actions > Secrets: `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` (la service_role), `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID` (varios separados por coma), `PUBLIC_URL` (el enlace del paso 5), `GEMINI_API_KEY`, `GROQ_API_KEY`, `MISTRAL_API_KEY`, `OPENAI_API_KEY` (deja vacíos los que no tengas).
4. Edita `docs/index.html` y pon tu Project URL y la clave **anon** en la segunda línea del script. Nunca pongas la service_role ahí.
5. Settings > Pages > Deploy from a branch > main > carpeta /docs. Tu enlace será `https://TU-USUARIO.github.io/NOMBRE-DEL-REPO/`.

## 4. Usarlo
Entra al enlace, inicia sesión, pulsa **Buscar ahora**, y en unos minutos aparecen los procesos y llegan los avisos. En **Mi empresa** pon razón social, RUC, teléfono y correo: salen en las cotizaciones. A tu amigo pásale el enlace con su correo y contraseña.

## Espacio gratis
Las bases y los TDR no se guardan en Supabase. Con la opción por defecto, las de procesos que te interesan llegan a tu Telegram como PDF y el resto se borra. Puedes elegir borrar todas en **Mi empresa**. Los procesos de más de 45 días sin seguimiento pierden el detalle pesado, pero se conserva el número para no repetirlos.

## Si algo falla
- El botón dice que no pudo iniciar: revisa los secretos `GITHUB_TOKEN` y `GITHUB_REPO` de la función y que el token siga vigente.
- La búsqueda falla: abre Actions > radar > la corrida. Si el SEACE no responde desde GitHub, puede estar bloqueando servidores de otros países.
- Supabase pausa proyectos tras 1 semana sin uso; el flujo `keepalive` hace una consulta semanal para evitarlo.

## Qué busca ahora
- **Procesos de selección:** licitaciones y adjudicaciones, con lectura de bases y TDR.
- **Compras menores (hasta 8 UIT):** las que están vigentes, con la hora límite para cotizar. Se cotiza dentro del SEACE (botón «Cotizar») y hace falta RNP vigente.
- **Alertas tempranas:** requerimientos que las entidades publican antes de convocar.
- **Mercado:** cada contrato que el radar lee en las fichas de procesos adjudicados (contratista y monto) alimenta la pestaña Mercado: quién contrata maquinaria, a quién y a qué tarifa estimada.
En «Mi empresa» puedes apagar cualquiera de las cuatro. Una búsqueda completa puede tardar hasta 45 minutos.

## Tarifas y cotización completa
En la pestaña **Tarifas** cargas tus precios por hora, viaje, día o mes, la movilización, la forma de pago y si el combustible, el operador y el IGV están incluidos. Desde cualquier proceso, «Generar cotización» arma la carta con los equipos que piden, las cantidades que dicen las bases, el subtotal, el IGV de 18 % y el total. Se envía por WhatsApp o correo, o se guarda como PDF (botón PDF y luego «Guardar como PDF» en el cuadro de impresión). Si las bases no dicen alguna cantidad, la carta lo avisa. No hace falta tocar Supabase para esto.

## PDF escaneados (OCR)
Si un PDF casi no tiene texto, el radar lo lee con Tesseract (idioma español). Lee hasta 60 páginas por documento: las primeras 12, las últimas 6 y páginas repartidas por el medio. Tiene un tope de 15 minutos de OCR por búsqueda (`OCR_SEGUNDOS`). El flujo de GitHub instala Tesseract solo. En tu laptop no hace falta, salvo que quieras probarlo allí (necesitas Tesseract con el paquete de español y Poppler).
