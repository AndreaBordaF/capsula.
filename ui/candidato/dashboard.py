import streamlit as st


# ==================================================
# DATOS DE DEMOSTRACIÓN
#
# IMPORTANTE:
# Estos datos son ficticios.
# No representan información real de Neon.
# ==================================================

DEMO_USER = {
    "nombre": "Alex",
    "vacantes_disponibles": 8,
    "postulaciones": 3,
    "evaluaciones": 2
}

DEMO_VACANTES = [
    {
        "id": 1,
        "titulo": "Analista de datos junior",
        "empresa": "Empresa de ejemplo",
        "categoria": "Análisis de datos",
        "descripcion": (
            "Se buscan conocimientos de Excel, Python "
            "y análisis de información."
        ),
        "afinidad": 85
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
        "afinidad": 72
    }
]

DEMO_ACTIVIDAD = [
    {
        "nombre": "Análisis de datos",
        "fecha": "12 de diciembre",
        "estado": "Evaluada"
    },
    {
        "nombre": "Organización de información",
        "fecha": "10 de diciembre",
        "estado": "Evaluada"
    }
]


# ==================================================
# COMPONENTES VISUALES
# ==================================================

def mostrar_metrica(titulo, valor, icono):

    with st.container(border=True):
        st.caption(f"{icono}  {titulo}")
        st.metric(
            label=titulo,
            value=valor,
            label_visibility="collapsed"
        )


def mostrar_vacante(vacante):

    with st.container(border=True):

        st.subheader(vacante["titulo"])

        st.caption(
            f'{vacante["empresa"]} · '
            f'{vacante["categoria"]}'
        )

        st.write(vacante["descripcion"])

        st.caption(
            f'Afinidad orientativa: {vacante["afinidad"]}%'
        )

        if st.button(
            "Ver vacante →",
            key=f"vacante_{vacante['id']}",
            use_container_width=True
        ):
            st.session_state["vacante_seleccionada"] = (
                vacante["id"]
            )

            # PUNTO DE CONEXIÓN:
            # Aquí se conectará la navegación al detalle
            # de la vacante seleccionada.


def mostrar_actividad(actividad):

    col1, col2 = st.columns([3, 1])

    with col1:
        st.markdown(f"**{actividad['nombre']}**")
        st.caption(actividad["fecha"])

    with col2:
        st.markdown(
            "<p style='color:#278568; "
            "text-align:right; font-weight:600;'>"
            "✓ Evaluada</p>",
            unsafe_allow_html=True
        )


# ==================================================
# DASHBOARD PRINCIPAL
# ==================================================

def mostrar_dashboard_candidato():

    # ----------------------------------------------
    # ENCABEZADO
    # ----------------------------------------------

    st.title(f"¡Hola, {DEMO_USER['nombre']}!")

    st.markdown(
        "<p style='color:#788392;'>"
        "Encuentra oportunidades y demuestra "
        "lo que sabes hacer.</p>",
        unsafe_allow_html=True
    )

    st.write("")

    # ----------------------------------------------
    # MÉTRICAS
    # ----------------------------------------------

    col1, col2, col3 = st.columns(3)

    with col1:
        mostrar_metrica(
            "Vacantes disponibles",
            DEMO_USER["vacantes_disponibles"],
            "💼"
        )

    with col2:
        mostrar_metrica(
            "Postulaciones enviadas",
            DEMO_USER["postulaciones"],
            "📨"
        )

    with col3:
        mostrar_metrica(
            "Evaluaciones recibidas",
            DEMO_USER["evaluaciones"],
            "🎯"
        )

    st.write("")

    # ----------------------------------------------
    # OPORTUNIDADES
    # ----------------------------------------------

    st.subheader("Oportunidades para ti")

    st.caption(
        "Explora vacantes que pueden ajustarse "
        "a tus habilidades."
    )

    # PUNTO DE CONEXIÓN CON BACKEND:
    # Reemplazar DEMO_VACANTES por:
    # db.public_vacancies(url)
    #
    # El filtrado y cálculo de afinidad pueden
    # reutilizar las funciones de app.py:
    # relevance(vacancy, cv)

    columnas = st.columns(2)

    for i, vacante in enumerate(DEMO_VACANTES):

        with columnas[i % 2]:
            mostrar_vacante(vacante)

    st.write("")

    if st.button(
        "Explorar todas las vacantes →",
        use_container_width=True
    ):

        # PUNTO DE CONEXIÓN:
        # Navegar a la página de exploración
        # de vacantes.

        st.session_state["dashboard_action"] = (
            "explorar_vacantes"
        )

    st.write("")

    # ----------------------------------------------
    # ACTIVIDAD RECIENTE
    # ----------------------------------------------

    st.subheader("Actividad reciente")

    with st.container(border=True):

        # PUNTO DE CONEXIÓN CON BACKEND:
        # Sustituir DEMO_ACTIVIDAD por las postulaciones
        # y evaluaciones del candidato autenticado.
        #
        # La versión actual de db.py debe revisarse
        # para identificar la consulta adecuada.

        for i, actividad in enumerate(DEMO_ACTIVIDAD):

            mostrar_actividad(actividad)

            if i < len(DEMO_ACTIVIDAD) - 1:
                st.divider()

    st.write("")

    # ----------------------------------------------
    # ACCESO A RESULTADOS
    # ----------------------------------------------

    if st.button(
        "Consultar mis evaluaciones →",
        use_container_width=True
    ):

        # PUNTO DE CONEXIÓN:
        # Navegar a la sección de resultados.

        st.session_state["dashboard_action"] = (
            "mis_resultados"
        )
