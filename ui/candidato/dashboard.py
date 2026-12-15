import streamlit as st


# ==================================================
# DATOS DE DEMOSTRACIÓN
# ==================================================
# Estos datos son ficticios y solo sirven para probar
# la interfaz. En producción, el backend debe entregar
# un diccionario con la misma estructura.
# ==================================================

def obtener_datos_demo():
    return {
        "usuario": {
            "nombre": "Alex",
        },
        "metricas": {
            "vacantes_disponibles": 8,
            "postulaciones": 3,
            "evaluaciones": 2,
        },
        "vacantes_recomendadas": [
            {
                "id": 1,
                "titulo": "Analista de datos junior",
                "empresa": "Empresa de ejemplo",
                "categoria": "Análisis de datos",
                "descripcion": (
                    "Se buscan conocimientos de Excel, Python "
                    "y análisis de información."
                ),
                "afinidad": 85,
            },
            {
                "id": 2,
                "titulo": "Asistente de operaciones",
                "empresa": "Empresa de ejemplo",
                "categoria": "Operaciones",
                "descripcion": (
                    "Se buscan habilidades de organización "
                    "y manejo de datos."
                ),
                "afinidad": 72,
            },
        ],
        "actividad_reciente": [
            {
                "nombre": "Analista de datos junior",
                "fecha": "12 de diciembre",
                "estado": "enviada",
            },
            {
                "nombre": "Asistente de operaciones",
                "fecha": "10 de diciembre",
                "estado": "borrador",
            },
        ],
    }


# ==================================================
# CONTRATO DE DATOS PARA LA INTEGRACIÓN
# ==================================================
# mostrar_dashboard_candidato(datos) espera:
#
# datos = {
#     "usuario": {"nombre": str},
#     "metricas": {
#         "vacantes_disponibles": int,
#         "postulaciones": int,
#         "evaluaciones": int,
#     },
#     "vacantes_recomendadas": [
#         {
#             "id": int,
#             "titulo": str,
#             "descripcion": str,
#             "empresa": str | None,       # opcional
#             "categoria": str | None,     # opcional
#             "afinidad": int | None,      # opcional, 0-100
#         }
#     ],
#     "actividad_reciente": [
#         {
#             "nombre": str,
#             "fecha": str | None,         # opcional
#             "estado": "borrador" | "enviada",
#         }
#     ],
# }
#
# Las claves opcionales pueden omitirse o tener valor None.
# El adaptador/backend prepara este diccionario; esta UI
# no consulta db.py ni calcula métricas.
# ==================================================


# ==================================================
# COMPONENTES VISUALES
# ==================================================

def mostrar_metrica(titulo, valor, icono):
    with st.container(border=True):
        st.caption(f"{icono}  {titulo}")
        st.metric(
            label=titulo,
            value=valor,
            label_visibility="collapsed",
        )


def mostrar_vacante(vacante):
    with st.container(border=True):
        st.subheader(vacante["titulo"])

        # Empresa y categoría no existen en la consulta
        # actual de db.public_vacancies; son opcionales.
        detalles = [
            valor
            for valor in (
                vacante.get("empresa"),
                vacante.get("categoria"),
            )
            if valor
        ]
        if detalles:
            st.caption(" · ".join(detalles))

        st.write(vacante["descripcion"])

        afinidad = vacante.get("afinidad")
        if afinidad is not None:
            st.caption(f"Afinidad orientativa: {afinidad}%")

        if st.button(
            "Ver vacante →",
            key=f"vacante_{vacante['id']}",
            use_container_width=True,
        ):
            st.session_state["vacante_seleccionada"] = vacante["id"]
            st.session_state["dashboard_action"] = "ver_vacante"


def mostrar_actividad(actividad):
    col1, col2 = st.columns([3, 1])

    with col1:
        st.markdown(f"**{actividad['nombre']}**")
        fecha = actividad.get("fecha")
        if fecha:
            st.caption(fecha)

    with col2:
        estado = actividad.get("estado", "desconocido")
        etiquetas = {
            "borrador": ("En progreso", "#788392"),
            "enviada": ("Enviada", "#278568"),
        }
        texto, color = etiquetas.get(estado, ("Estado no disponible", "#788392"))

        st.markdown(
            f"<p style='color:{color}; text-align:right; "
            f"font-weight:600;'>{texto}</p>",
            unsafe_allow_html=True,
        )


# ==================================================
# DASHBOARD PRINCIPAL
# ==================================================

def mostrar_dashboard_candidato(datos):
    """Renderiza el dashboard usando el contrato de datos documentado arriba."""

    usuario = datos["usuario"]
    metricas = datos["metricas"]
    vacantes = datos.get("vacantes_recomendadas", [])
    actividades = datos.get("actividad_reciente", [])

    # Encabezado
    nombre = usuario.get("nombre") or "candidato"
    st.title(f"¡Hola, {nombre}!")

    st.markdown(
        "<p style='color:#788392;'>"
        "Encuentra oportunidades y demuestra "
        "lo que sabes hacer.</p>",
        unsafe_allow_html=True,
    )

    st.write("")

    # Métricas
    col1, col2, col3 = st.columns(3)

    with col1:
        mostrar_metrica(
            "Vacantes disponibles",
            metricas["vacantes_disponibles"],
            "💼",
        )

    with col2:
        mostrar_metrica(
            "Postulaciones enviadas",
            metricas["postulaciones"],
            "📨",
        )

    with col3:
        mostrar_metrica(
            "Evaluaciones recibidas",
            metricas["evaluaciones"],
            "🎯",
        )

    st.write("")

    # Oportunidades
    st.subheader("Oportunidades para ti")
    st.caption(
        "Explora vacantes que pueden ajustarse "
        "a tus habilidades."
    )

    if vacantes:
        columnas = st.columns(2)
        for i, vacante in enumerate(vacantes):
            with columnas[i % 2]:
                mostrar_vacante(vacante)
    else:
        st.info("Todavía no hay vacantes recomendadas.")

    st.write("")

    if st.button(
        "Explorar todas las vacantes →",
        use_container_width=True,
    ):
        st.session_state["dashboard_action"] = "explorar_vacantes"

    st.write("")

    # Actividad reciente
    st.subheader("Actividad reciente")

    with st.container(border=True):
        if actividades:
            for i, actividad in enumerate(actividades):
                mostrar_actividad(actividad)
                if i < len(actividades) - 1:
                    st.divider()
        else:
            st.caption("Todavía no tienes actividad registrada.")

    st.write("")

    # Acceso a resultados
    if st.button(
        "Consultar mis evaluaciones →",
        use_container_width=True,
    ):
        st.session_state["dashboard_action"] = "mis_resultados"


# ==================================================
# PREVISUALIZACIÓN LOCAL
# ==================================================
# Para probar este módulo desde un archivo temporal:
#
# datos = obtener_datos_demo()
# mostrar_dashboard_candidato(datos)
#
# En la aplicación integrada, el llamador debe pasar
# los datos reales preparados por la capa de integración.
# ==================================================
