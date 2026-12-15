# MVP de reclutamiento práctico

## Arranque local

Requisitos: Python 3.11+, `uv`, una base PostgreSQL de Neon y una clave de Gemini, Groq o una API compatible con OpenAI.

```bash
cp .env.example .env
# Edita .env con DATABASE_URL y GEMINI_API_KEY o GROQ_API_KEY (u OPENAI_API_KEY)
uv sync
uv run streamlit run app.py
```

La app crea las tablas de `schema.sql` y tres ejercicios base en el primer arranque.
También registra de forma idempotente dos casos prácticos de Excel; al iniciar
con una base existente se añaden `categoria` y `excel_case` a `ejercicios`.
Los ejercicios base se clasifican como Python, SQL, Excel o general; los
generados por IA se clasifican como Python/SQL cuando sus habilidades lo
indiquen, y en los demás casos como general. Solo los dos casos Excel base
tienen plantilla y vista Excel: el empleador debe seleccionarlos al publicar
una vacante para que aparezcan al candidato.
`app.py` utiliza la interfaz de acceso de `views/auth_layout.py`. Al iniciar sesión
se elige el tipo de cuenta; solo se muestran las funciones de ese rol. En el
registro, el CV del candidato y el RUT de la empresa son opcionales. El CV
puede ser texto o un archivo `.txt` UTF-8; sin CV, la afinidad con las
vacantes aparece como 0 %. El RUT y el representante se guardan en la tabla
de empleadores; las columnas se agregan automáticamente al arrancar si la
base ya existía. `login_preview.py` sigue siendo solo una vista previa.
Las pruebas Excel se descargan, se resuelven con fórmulas y se guardan tras
recalcularlas en Excel o LibreOffice; después se suben desde la vacante.
La auditoría no ejecuta fórmulas, rechaza cambios en los datos originales y
guarda el puntaje por celdas correctas con fórmula en la postulación. El
comentario de Groq es opcional y requiere `GROQ_API_KEY` en `.env` o Secrets;
se puede usar `EXCEL_GROQ_MODEL` para cambiar el modelo. La clave nunca se
introduce en la interfaz ni debe escribirse en el código.
La puntuación se basa en los valores calculados guardados dentro del `.xlsx`;
no constituye una verificación antifraude de fórmulas ni reemplaza la revisión humana.
Las claves se buscan en este orden: `GEMINI_API_KEY`, `GROQ_API_KEY`,
`OPENAI_API_KEY`. Si configuras más de una, usa `AI_PROVIDER=gemini`,
`AI_PROVIDER=groq` o `AI_PROVIDER=openai` para elegir. Modelos predeterminados:
`gemini-3.5-flash-lite` y `openai/gpt-oss-20b`; puedes cambiarlos con
`GEMINI_MODEL` o `GROQ_MODEL`. Si usas DeepSeek, configura
`AI_PROVIDER=openai`, `OPENAI_API_KEY`, `OPENAI_BASE_URL=https://api.deepseek.com`
y `OPENAI_MODEL=deepseek-chat`. Usa un modelo compatible con JSON object mode.

## Publicación en Streamlit Community Cloud

1. Sube `app.py`, `db.py`, `ai.py`, `views/`, `schema.sql`, `pyproject.toml` y
   `requirements.txt` a un repositorio GitHub. No subas `.env` ni contraseñas.
2. En [share.streamlit.io](https://share.streamlit.io), crea una app apuntando
   al repositorio, rama y archivo principal `app.py`.
3. En **Advanced settings → Secrets**, introduce:

   ```toml
   DATABASE_URL = "postgresql://usuario:clave@host.neon.tech/base?sslmode=require"
   AI_PROVIDER = "gemini"
   GEMINI_API_KEY = "clave-real"
   # Alternativa Groq:
   # AI_PROVIDER = "groq"
   # GROQ_API_KEY = "clave-real"
   # GROQ_MODEL = "openai/gpt-oss-20b"
   ```

4. Publica. Cloud instala las dependencias de `requirements.txt`; `uv` administra
   el entorno local y genera ese archivo con:
   `uv pip compile pyproject.toml -o requirements.txt`.

El tiempo de publicación depende de Neon, el proveedor de IA y la instalación
de paquetes; no se garantiza un despliegue cronometrado de cinco minutos.

## Reglas y límites del prototipo

- Ambos roles requieren contraseña y el tipo de cuenta se selecciona al
  iniciar sesión. Cada consulta de vacantes/rankings de empleador está
  filtrada por su ID autenticado.
- El CV opcional se pega o se sube en formato UTF-8 `.txt`. El porcentaje de afinidad
  es una coincidencia sencilla de palabras, no un juicio de idoneidad.
- Cada pulsación de «Guardar respuesta / registrar intento» persiste un intento
  y la versión de la respuesta. No se ejecuta código del candidato.
- La IA propone métricas de exactitud, método y gravedad; el servidor calcula:
  `50 % exactitud + 30 % método + 10 % intentos + 10 % (100 − gravedad)`.
  Cada ejercicio tiene el mismo peso. Un fallo de la API deja el borrador
  disponible para reintento.
- La evaluación generativa puede equivocarse y debe ser revisada por una
  persona antes de tomar decisiones de contratación. Para producción faltan
  recuperación de contraseña, protección frente a abuso, auditoría y política
  de privacidad/retención de datos.
