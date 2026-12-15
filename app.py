import os
import re

import streamlit as st
from dotenv import load_dotenv

import ai
import db

load_dotenv()
st.set_page_config(page_title="Pruebas prácticas", page_icon="🧩", layout="wide")


def setting(name, default=None):
    if os.getenv(name):
        return os.environ[name]
    try:
        return st.secrets.get(name, default)
    except Exception:
        return default


url = setting("DATABASE_URL")
if not url:
    st.error("Configura DATABASE_URL en .env o en Secrets de Streamlit.")
    st.stop()
try:
    ai_config = ai.configure(setting)
except ValueError as exc:
    st.error(str(exc))
    st.stop()


@st.cache_resource
def prepare(database_url):
    db.init_db(database_url)
    return True


try:
    prepare(url)
except Exception as exc:
    st.error(f"No se pudo conectar/inicializar Neon: {exc}")
    st.stop()


def words(text):
    stop = {"para", "como", "con", "que", "del", "las", "los", "una", "por", "and", "the", "de", "en"}
    return set(re.findall(r"[a-z0-9+#.]{3,}", text.lower())) - stop


def relevance(vacancy, cv):
    needed = words(vacancy["requisitos"])
    return round(100 * len(needed & words(cv)) / max(1, len(needed)))


def employer():
    employer_id = st.session_state.get("employer_id")
    if not employer_id:
        st.subheader("Acceso empleador")
        mode = st.radio("Cuenta", ["Entrar", "Crear cuenta"], horizontal=True)
        with st.form("employer_auth"):
            name = st.text_input("Nombre de empresa") if mode == "Crear cuenta" else ""
            email = st.text_input("Correo")
            password = st.text_input("Contraseña", type="password")
            if st.form_submit_button(mode):
                try:
                    employer_id = (
                        db.register_employer(url, name, email, password)
                        if mode == "Crear cuenta"
                        else db.login_employer(url, email, password)
                    )
                    if not employer_id:
                        raise ValueError("Credenciales incorrectas.")
                    st.session_state.employer_id = employer_id
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
        return

    st.subheader("Crear vacante")
    title = st.text_input("Título", key="title")
    description = st.text_area("Descripción", key="description")
    requirements = st.text_area("Requisitos técnicos", key="requirements")
    signature = (title, description, requirements)
    if st.session_state.get("suggestion_signature") != signature:
        st.session_state.pop("generated", None)
        st.session_state.suggestion_signature = signature
    if st.button("Sugerir ejercicios con IA", disabled=not (title and requirements and ai_config)):
        try:
            with st.spinner("Generando pruebas..."):
                st.session_state.generated = ai.generate_exercises(
                    ai_config.api_key, ai_config.model, title, requirements, ai_config.base_url
                )
        except Exception as exc:
            st.error(f"No se pudieron generar ejercicios: {exc}")
    if not ai_config:
        st.info("Configura GEMINI_API_KEY, GROQ_API_KEY u OPENAI_API_KEY para usar la IA.")

    suggestions = db.base_exercises(url) + st.session_state.get("generated", [])
    labels = {f"{i}: {item['titulo']} ({item['origen']})": item for i, item in enumerate(suggestions)}
    chosen = st.multiselect("Ejercicios definitivos", list(labels), key="selected_exercises")
    for label in chosen:
        item = labels.get(label)
        if item:
            with st.expander(label):
                st.write(item["enunciado"])
                st.caption(f"Criterios: {item['criterios']}")
    if st.button("Guardar vacante"):
        try:
            selected = [labels[label] for label in chosen if label in labels]
            vacancy_id = db.create_vacancy(url, employer_id, title, description, requirements, selected)
            st.success(f"Vacante #{vacancy_id} publicada.")
        except Exception as exc:
            st.error(str(exc))

    st.divider()
    st.subheader("Mis vacantes y ranking")
    vacancies = db.employer_vacancies(url, employer_id)
    for vacancy in vacancies:
        with st.expander(f"#{vacancy['id']} · {vacancy['titulo']}"):
            st.write(vacancy["descripcion"])
            people = db.ranking(url, employer_id, vacancy["id"])
            if not people:
                st.caption("Aún no hay postulaciones enviadas.")
            for person in people:
                attempts = sum(int(n) for n in person["intentos"].values())
                st.markdown(f"**{person['nombre']}** · {person['email']} · **{person['puntaje']}/100** · {attempts} intentos")
                st.write(person["feedback"]["resumen"])
                with st.expander(f"Feedback completo: {person['nombre']}"):
                    st.json(person["feedback"]["ejercicios"])


def candidate():
    candidate_id = st.session_state.get("candidate_id")
    if not candidate_id:
        st.subheader("Acceso candidato")
        st.caption("Primera vez: nombre, correo, CV y contraseña. Después: correo y contraseña.")
        with st.form("candidate_auth"):
            name = st.text_input("Nombre")
            email = st.text_input("Correo")
            password = st.text_input("Contraseña", type="password")
            cv_text = st.text_area("Pega el texto de tu CV (opcional si ya tienes cuenta)")
            cv_file = st.file_uploader("O sube tu CV en .txt", type=["txt"])
            if st.form_submit_button("Entrar / crear perfil"):
                try:
                    cv = cv_file.getvalue().decode("utf-8") if cv_file else cv_text
                    candidate_id = db.candidate_access(url, name, email, cv, password)
                    st.session_state.candidate_id = candidate_id
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
        return

    cv = db.candidate_cv(url, candidate_id)
    st.subheader("Descubrir vacantes")
    search = st.text_input("Buscar por título o requisitos")
    vacancies = db.public_vacancies(url)
    vacancies = [v for v in vacancies if search.lower() in (v["titulo"] + " " + v["requisitos"]).lower()]
    vacancies.sort(key=lambda v: relevance(v, cv), reverse=True)
    st.caption("Afinidad orientativa: coincidencia de palabras entre requisitos y CV; no afecta la evaluación.")
    for vacancy in vacancies:
        vacancy_id = vacancy["id"]
        with st.expander(f"{vacancy['titulo']} · afinidad {relevance(vacancy, cv)}%"):
            st.write(vacancy["descripcion"])
            st.caption(f"Requisitos: {vacancy['requisitos']}")
            exercises = db.vacancy_exercises(url, vacancy_id)
            state = db.draft(url, candidate_id, vacancy_id)
            if state["estado"] == "enviada":
                st.success(f"Postulación enviada · Puntaje: {state['puntaje']}/100")
                st.json(state["feedback"])
                continue
            for exercise in exercises:
                key = str(exercise["id"])
                st.markdown(f"**{exercise['titulo']}**")
                st.write(exercise["enunciado"])
                st.caption(f"Criterios: {exercise['criterios']}")
                text_key = f"answer_{candidate_id}_{vacancy_id}_{key}"
                answer = st.text_area(
                    "Código o respuesta",
                    value=state["respuestas"].get(key, ""),
                    key=text_key,
                    height=140,
                )
                st.caption(f"Intentos registrados: {state['intentos'].get(key, 0)}")
                if st.button("Guardar respuesta / registrar intento", key=f"try_{candidate_id}_{vacancy_id}_{key}"):
                    try:
                        count = db.save_attempt(url, candidate_id, vacancy_id, exercise["id"], answer)
                        st.success(f"Intento #{count} guardado.")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))
            if st.button("Enviar postulación y evaluar", key=f"submit_{candidate_id}_{vacancy_id}"):
                current = db.draft(url, candidate_id, vacancy_id)
                if not ai_config:
                    st.error("La evaluación requiere GEMINI_API_KEY, GROQ_API_KEY u OPENAI_API_KEY.")
                elif not exercises or any(
                    not current["respuestas"].get(str(item["id"])) or not current["intentos"].get(str(item["id"]))
                    for item in exercises
                ):
                    st.error("Guarda al menos un intento en cada ejercicio antes de enviar.")
                else:
                    try:
                        with st.spinner("Evaluando respuestas..."):
                            feedback, score = ai.evaluate(
                                ai_config.api_key, ai_config.model, exercises,
                                current["respuestas"], current["intentos"], ai_config.base_url
                            )
                            db.submit(url, candidate_id, vacancy_id, current["intentos"], feedback, score)
                        st.rerun()
                    except Exception as exc:
                        st.error(f"No se completó la evaluación; puedes reintentar: {exc}")


st.title("🧩 Reclutamiento por pruebas prácticas")
role = st.sidebar.radio("Rol de la demo", ["Candidato", "Empleador"])
if st.session_state.get("active_role") != role:
    st.session_state.pop("candidate_id", None)
    st.session_state.pop("employer_id", None)
    st.session_state.active_role = role
if st.sidebar.button("Cerrar sesión"):
    st.session_state.pop("candidate_id", None)
    st.session_state.pop("employer_id", None)
    st.rerun()
if role == "Empleador":
    employer()
else:
    candidate()
