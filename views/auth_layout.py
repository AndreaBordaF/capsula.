import streamlit as st

import db


def iniciar_sesion(rol, identificador):
    st.session_state.pop("candidate_id", None)
    st.session_state.pop("employer_id", None)
    st.session_state[f"{rol}_id"] = identificador
    st.rerun()


# ==========================================
# ESTILOS
# ==========================================

def cargar_estilos_auth():

    st.markdown("""
        <style>
        .auth-brand {
            background-color: #263447;
            padding: 2.5rem 2rem;
            border-radius: 14px;
            color: white;
            min-height: 400px;
        }

        .auth-brand h1 {
            color: white;
            font-size: 2.3rem;
            margin-bottom: 2rem;
        }

        .auth-brand h2 {
            color: white;
            font-size: 1.8rem;
            line-height: 1.3;
        }

        .auth-brand p {
            color: #D5DCE5;
            font-size: 1rem;
            line-height: 1.6;
        }

        .auth-caption {
            color: #788392;
            font-size: 0.9rem;
        }

        div.stButton > button[kind="primary"] {
            background-color: #E87935;
            border-color: #E87935;
            color: white;
        }
        </style>
    """, unsafe_allow_html=True)


# ==========================================
# PANEL DE MARCA
# ==========================================

def mostrar_panel_marca():

    st.markdown("""
        <div class="auth-brand">
            <h1>capsula<span style="color:#E87935">.</span></h1>

            <h2>El talento se demuestra.</h2>

            <p>
                Desarrolla habilidades, resuelve desafíos
                reales y conecta tu talento con nuevas
                oportunidades.
            </p>
        </div>
    """, unsafe_allow_html=True)


# ==========================================
# INICIO DE SESIÓN
# ==========================================

def mostrar_login(database_url):

    st.title("Bienvenido a Capsula")
    st.caption("Ingresa a tu cuenta para continuar.")

    with st.form("form_login"):
        rol = st.radio("Tipo de cuenta", ["Candidato", "Empleador"], horizontal=True)

        correo = st.text_input(
            "Correo electrónico",
            placeholder="nombre@correo.com"
        )

        password = st.text_input(
            "Contraseña",
            type="password",
            placeholder="Ingresa tu contraseña"
        )

        ingresar = st.form_submit_button(
            "Iniciar sesión",
            width="stretch",
            type="primary"
        )

        if ingresar:
            if not correo or not password:
                st.warning("Completa ambos campos.")
            elif not database_url:
                st.info("Esta es una vista previa. Abre app.py para iniciar sesión.")
            else:
                try:
                    if rol == "Empleador":
                        identificador = db.login_employer(database_url, correo, password)
                        tipo = "employer"
                    else:
                        identificador = db.login_candidate(database_url, correo, password)
                        tipo = "candidate"
                    if not identificador:
                        raise ValueError("Credenciales incorrectas.")
                    iniciar_sesion(tipo, identificador)
                except ValueError as exc:
                    st.error(str(exc))
                except Exception:
                    st.error("No se pudo iniciar sesión. Inténtalo de nuevo.")

    st.write("")

    if st.button("¿Olvidaste tu contraseña?"):
        st.session_state.vista_auth = "recuperar"
        st.rerun()

    st.divider()

    st.write("¿Todavía no tienes una cuenta?")

    if st.button("Crear una cuenta", width="stretch"):
        st.session_state.vista_auth = "registro"
        st.rerun()


# ==========================================
# SELECCIÓN DE TIPO DE REGISTRO
# ==========================================

def mostrar_seleccion_registro():

    st.title("Únete a Capsula")
    st.caption("Selecciona el tipo de cuenta que deseas crear.")

    col1, col2 = st.columns(2)

    with col1:
        with st.container(border=True):
            st.subheader("Candidato")
            st.write(
                "Demuestra tus habilidades y "
                "conecta con oportunidades laborales."
            )

            if st.button(
                "Soy candidato",
                width="stretch"
            ):
                st.session_state.vista_auth = "registro_candidato"
                st.rerun()

    with col2:
        with st.container(border=True):
            st.subheader("Empleador")
            st.write(
                "Encuentra talento y conoce las "
                "competencias de los candidatos."
            )

            if st.button(
                "Soy empleador",
                width="stretch"
            ):
                st.session_state.vista_auth = "registro_empleador"
                st.rerun()

    st.divider()

    if st.button("Volver al inicio de sesión"):
        st.session_state.vista_auth = "login"
        st.rerun()


# ==========================================
# REGISTRO DE CANDIDATO
# ==========================================

def mostrar_registro_candidato(database_url):

    st.title("Crea tu cuenta de candidato")
    st.caption("Comienza a demostrar lo que sabes hacer.")

    with st.form("form_registro_candidato"):

        nombre = st.text_input("Nombre")
        apellido = st.text_input("Apellido")
        correo = st.text_input("Correo electrónico")

        password = st.text_input(
            "Contraseña",
            type="password"
        )

        confirmar = st.text_input(
            "Confirmar contraseña",
            type="password"
        )

        st.caption("CV opcional: puedes agregarlo para calcular afinidad con las vacantes.")
        cv_texto = st.text_area("Texto de tu CV (opcional)")
        cv_archivo = st.file_uploader("O sube tu CV en .txt (opcional)", type=["txt"])

        registrar = st.form_submit_button(
            "Crear cuenta",
            width="stretch",
            type="primary"
        )

        if registrar:

            if not all([nombre, apellido, correo, password, confirmar]):
                st.warning("Completa todos los campos.")

            elif password != confirmar:
                st.error("Las contraseñas no coinciden.")

            elif not database_url:
                st.info("Esta es una vista previa. Abre app.py para crear tu cuenta.")

            else:
                try:
                    cv = cv_archivo.getvalue().decode("utf-8") if cv_archivo else cv_texto
                    identificador = db.register_candidate(
                        database_url, f"{nombre.strip()} {apellido.strip()}", correo, cv, password
                    )
                    iniciar_sesion("candidate", identificador)
                except UnicodeDecodeError:
                    st.error("El archivo de CV debe estar codificado en UTF-8.")
                except ValueError as exc:
                    st.error(str(exc))
                except Exception:
                    st.error("No se pudo crear la cuenta. Inténtalo de nuevo.")

    if st.button("Volver"):
        st.session_state.vista_auth = "registro"
        st.rerun()


# ==========================================
# REGISTRO DE EMPLEADOR
# ==========================================

def mostrar_registro_empleador(database_url):

    st.title("Registra tu empresa")
    st.caption("Conecta tu organización con nuevo talento.")

    with st.form("form_registro_empleador"):

        empresa = st.text_input("Nombre de la empresa")
        rut = st.text_input("RUT de la empresa (opcional)")
        representante = st.text_input(
            "Nombre del representante"
        )
        correo = st.text_input("Correo corporativo")

        password = st.text_input(
            "Contraseña",
            type="password"
        )

        confirmar = st.text_input(
            "Confirmar contraseña",
            type="password"
        )

        registrar = st.form_submit_button(
            "Registrar empresa",
            width="stretch",
            type="primary"
        )

        if registrar:

            if not all([
                empresa, representante,
                correo, password, confirmar
            ]):
                st.warning("Completa todos los campos.")

            elif password != confirmar:
                st.error("Las contraseñas no coinciden.")

            elif not database_url:
                st.info("Esta es una vista previa. Abre app.py para crear tu cuenta.")

            else:
                try:
                    identificador = db.register_employer(
                        database_url, empresa, correo, password,
                        rut=rut, representative=representante
                    )
                    iniciar_sesion("employer", identificador)
                except ValueError as exc:
                    st.error(str(exc))
                except Exception:
                    st.error("No se pudo crear la cuenta. Inténtalo de nuevo.")

    if st.button("Volver"):
        st.session_state.vista_auth = "registro"
        st.rerun()


# ==========================================
# RECUPERACIÓN DE CONTRASEÑA
# ==========================================

def mostrar_recuperacion():

    st.title("Recuperar contraseña")
    st.caption(
        "Ingresa tu correo para iniciar el proceso "
        "de recuperación."
    )

    with st.form("form_recuperacion"):

        correo = st.text_input("Correo electrónico")

        enviar = st.form_submit_button(
            "Enviar instrucciones",
            use_container_width=True,
            type="primary"
        )

        if enviar:
            if correo:
                st.info("La recuperación de contraseña aún no está disponible. No se enviaron instrucciones.")
            else:
                st.warning("Ingresa tu correo electrónico.")

    if st.button("Volver al inicio de sesión"):
        st.session_state.vista_auth = "login"
        st.rerun()


# ==========================================
# VISTA PRINCIPAL DE AUTENTICACIÓN
# ==========================================

def mostrar_auth_layout(database_url=None):

    cargar_estilos_auth()

    if "vista_auth" not in st.session_state:
        st.session_state.vista_auth = "login"

    izquierda, derecha = st.columns([1, 1.15], gap="large")

    with izquierda:
        mostrar_panel_marca()

    with derecha:

        vista = st.session_state.vista_auth

        if vista == "login":
            mostrar_login(database_url)

        elif vista == "registro":
            mostrar_seleccion_registro()

        elif vista == "registro_candidato":
            mostrar_registro_candidato(database_url)

        elif vista == "registro_empleador":
            mostrar_registro_empleador(database_url)

        elif vista == "recuperar":
            mostrar_recuperacion()
