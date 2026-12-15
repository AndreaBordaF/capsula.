import hashlib
import hmac
import re
import secrets
from pathlib import Path

import psycopg2
from psycopg2.extras import Json, RealDictCursor

from views.test_excel_example import EXERCISES


BASE = [
    ("Depuración Python", "Encuentra y corrige un fallo de lógica en una función que elimina duplicados manteniendo el orden. Explica la complejidad y muestra el código corregido.", "Conserva el orden; evita duplicados; explica complejidad y casos límite.", "python, algoritmos"),
    ("Consulta SQL", "Escribe una consulta PostgreSQL que devuelva los tres clientes con mayor facturación total, incluyendo empates, a partir de ventas(cliente_id, importe). Explica NULL y empates.", "Agrupación correcta, ranking con empates y tratamiento de NULL.", "sql, postgresql"),
    ("API resiliente", "Diseña en pseudocódigo un endpoint idempotente de creación de órdenes. Explica concurrencia, validaciones y respuestas de error.", "Idempotencia, transacciones, concurrencia y manejo de errores.", "api, backend, arquitectura"),
]


def connect(url):
    return psycopg2.connect(url, connect_timeout=8, cursor_factory=RealDictCursor)


def init_db(url):
    with connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))
            for title, task, criteria, skills in BASE:
                category = "python" if "python" in skills else "sql" if "sql" in skills else "general"
                cur.execute(
                    """INSERT INTO ejercicios (titulo,enunciado,criterios,habilidades,origen,categoria)
                       SELECT %s,%s,%s,%s,'base',%s WHERE NOT EXISTS
                       (SELECT 1 FROM ejercicios WHERE vacante_id IS NULL AND titulo=%s)""",
                    (title, task, criteria, skills, category, title),
                )
                cur.execute(
                    "UPDATE ejercicios SET categoria=%s WHERE titulo=%s AND categoria='general'",
                    (category, title),
                )
            for case_key, exercise in EXERCISES.items():
                cur.execute(
                    """INSERT INTO ejercicios (titulo,enunciado,criterios,habilidades,origen,categoria,excel_case)
                       VALUES (%s,%s,%s,'excel, contabilidad','base','excel',%s)
                       ON CONFLICT DO NOTHING""",
                    (exercise["title"], exercise["brief"], "Resolver la plantilla Excel sin alterar los datos base.", case_key),
                )


def password_hash(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310000)
    return f"{salt.hex()}:{digest.hex()}"


def verify_password(password, stored):
    try:
        salt, digest = stored.split(":")
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 310000)
        return hmac.compare_digest(actual, bytes.fromhex(digest))
    except (ValueError, TypeError):
        return False


def register_employer(url, name, email, password, rut="", representative=""):
    email = email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or not name.strip() or len(password) < 8:
        raise ValueError("Indica nombre, correo válido y contraseña de 8 caracteres o más.")
    try:
        with connect(url) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO empleadores (nombre,email,password_hash,rut,representante)
                       VALUES (%s,%s,%s,%s,%s) RETURNING id""",
                    (name.strip(), email, password_hash(password), rut.strip() or None, representative.strip() or None),
                )
                return cur.fetchone()["id"]
    except psycopg2.IntegrityError as exc:
        if exc.pgcode != "23505":
            raise
        raise ValueError("El correo ya está registrado.") from exc


def login_employer(url, email, password):
    with connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, password_hash FROM empleadores WHERE email=%s", (email.strip().lower(),))
            row = cur.fetchone()
            return row["id"] if row and verify_password(password, row["password_hash"]) else None


def login_candidate(url, email, password):
    with connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id,password_hash FROM candidatos WHERE email=%s", (email.strip().lower(),))
            row = cur.fetchone()
            return row["id"] if row and verify_password(password, row["password_hash"]) else None


def register_candidate(url, name, email, cv, password):
    email = email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or not name.strip() or len(password) < 8:
        raise ValueError("Indica nombre, correo válido y contraseña de 8 caracteres o más.")
    try:
        with connect(url) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO candidatos (nombre,email,cv,password_hash) VALUES (%s,%s,%s,%s) RETURNING id",
                    (name.strip(), email, cv.strip()[:30000], password_hash(password)),
                )
                return cur.fetchone()["id"]
    except psycopg2.IntegrityError as exc:
        if exc.pgcode != "23505":
            raise
        raise ValueError("El correo ya está registrado.") from exc


def candidate_access(url, name, email, cv, password):
    email = email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or not password:
        raise ValueError("Indica correo válido y contraseña.")
    with connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id,password_hash FROM candidatos WHERE email=%s FOR UPDATE", (email,))
            existing = cur.fetchone()
            if existing:
                if not verify_password(password, existing["password_hash"]):
                    raise ValueError("Contraseña incorrecta.")
                if cv.strip():
                    cur.execute(
                        "UPDATE candidatos SET cv=%s WHERE id=%s",
                        (cv.strip()[:30000], existing["id"]),
                    )
                return existing["id"]
            if not name.strip() or len(password) < 8:
                raise ValueError("Para crear el perfil indica nombre y contraseña de 8 caracteres o más.")
            cur.execute(
                "INSERT INTO candidatos (nombre,email,cv,password_hash) VALUES (%s,%s,%s,%s) RETURNING id",
                (name.strip(), email, cv.strip()[:30000], password_hash(password)),
            )
            return cur.fetchone()["id"]


def candidate_cv(url, candidate_id):
    with connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT cv FROM candidatos WHERE id=%s", (candidate_id,))
            row = cur.fetchone()
            return row["cv"] if row else ""


def base_exercises(url):
    with connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id,titulo,enunciado,criterios,habilidades,origen,categoria,excel_case FROM ejercicios WHERE vacante_id IS NULL ORDER BY id")
            return [dict(r) for r in cur.fetchall()]


def create_vacancy(url, employer_id, title, description, requirements, selected):
    if not all(x.strip() for x in (title, description, requirements)) or not selected:
        raise ValueError("Completa la vacante y selecciona al menos un ejercicio.")
    with connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO vacantes (empleador_id,titulo,descripcion,requisitos) VALUES (%s,%s,%s,%s) RETURNING id",
                (employer_id, title.strip(), description.strip(), requirements.strip()),
            )
            vacancy_id = cur.fetchone()["id"]
            for item in selected:
                if item["origen"] == "base":
                    cur.execute(
                        """INSERT INTO ejercicios (vacante_id,titulo,enunciado,criterios,habilidades,origen,categoria,excel_case)
                       SELECT %s,titulo,enunciado,criterios,habilidades,'base',categoria,excel_case
                           FROM ejercicios WHERE id=%s AND vacante_id IS NULL AND origen='base'
                           RETURNING id""",
                        (vacancy_id, item["id"]),
                    )
                    if not cur.fetchone():
                        raise ValueError("Ejercicio base inválido.")
                else:
                    skills = item["habilidades"].lower()
                    category = next(
                        (name for name in ("python", "sql") if re.search(rf"\b{name}\b", skills)),
                        "general",
                    )
                    cur.execute(
                        """INSERT INTO ejercicios (vacante_id,titulo,enunciado,criterios,habilidades,origen,categoria)
                           VALUES (%s,%s,%s,%s,%s,'ia',%s)""",
                        (vacancy_id, item["titulo"], item["enunciado"], item["criterios"], item["habilidades"], category),
                    )
            return vacancy_id


def employer_vacancies(url, employer_id):
    with connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id,titulo,descripcion,requisitos FROM vacantes WHERE empleador_id=%s ORDER BY id DESC", (employer_id,))
            return [dict(r) for r in cur.fetchall()]


def public_vacancies(url):
    with connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id,titulo,descripcion,requisitos FROM vacantes ORDER BY id DESC")
            return [dict(r) for r in cur.fetchall()]


def vacancy_exercises(url, vacancy_id):
    with connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id,titulo,enunciado,criterios,categoria,excel_case FROM ejercicios WHERE vacante_id=%s ORDER BY id",
                (vacancy_id,),
            )
            return [dict(r) for r in cur.fetchall()]


def draft(url, candidate_id, vacancy_id):
    with connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT estado,respuestas,intentos,puntaje,feedback FROM postulaciones WHERE candidato_id=%s AND vacante_id=%s",
                (candidate_id, vacancy_id),
            )
            row = cur.fetchone()
            return dict(row) if row else {"estado": "borrador", "respuestas": {}, "intentos": {}}


def save_attempt(url, candidate_id, vacancy_id, exercise_id, answer):
    if not answer.strip():
        raise ValueError("Escribe una respuesta antes de registrar el intento.")
    with connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM ejercicios WHERE id=%s AND vacante_id=%s",
                (exercise_id, vacancy_id),
            )
            if not cur.fetchone():
                raise ValueError("Ejercicio no perteneciente a la vacante.")
            cur.execute(
                """INSERT INTO postulaciones (vacante_id,candidato_id)
                   VALUES (%s,%s) ON CONFLICT (vacante_id,candidato_id) DO NOTHING""",
                (vacancy_id, candidate_id),
            )
            cur.execute(
                """SELECT id,estado,respuestas,intentos FROM postulaciones
                   WHERE candidato_id=%s AND vacante_id=%s FOR UPDATE""",
                (candidate_id, vacancy_id),
            )
            row = cur.fetchone()
            if row["estado"] != "borrador":
                raise ValueError("Esta postulación ya fue enviada.")
            key = str(exercise_id)
            responses = dict(row["respuestas"])
            attempts = dict(row["intentos"])
            responses[key] = answer.strip()[:15000]
            attempts[key] = int(attempts.get(key, 0)) + 1
            cur.execute(
                "UPDATE postulaciones SET respuestas=%s,intentos=%s WHERE id=%s",
                (Json(responses), Json(attempts), row["id"]),
            )
            return attempts[key]


def submit(url, candidate_id, vacancy_id, expected_attempts, feedback, score):
    with connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """UPDATE postulaciones SET estado='enviada', feedback=%s, puntaje=%s, enviada_en=now()
                   WHERE candidato_id=%s AND vacante_id=%s AND estado='borrador' AND intentos=%s
                   RETURNING id""",
                (Json(feedback), score, candidate_id, vacancy_id, Json(expected_attempts)),
            )
            if not cur.fetchone():
                raise ValueError("La postulación cambió durante la evaluación; recarga y vuelve a intentar.")


def ranking(url, employer_id, vacancy_id):
    with connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """SELECT c.nombre,c.email,p.puntaje,p.intentos,p.feedback
                   FROM postulaciones p
                   JOIN candidatos c ON c.id=p.candidato_id
                   JOIN vacantes v ON v.id=p.vacante_id
                   WHERE v.id=%s AND v.empleador_id=%s AND p.estado='enviada'
                   ORDER BY p.puntaje DESC, p.enviada_en ASC""",
                (vacancy_id, employer_id),
            )
            return [dict(r) for r in cur.fetchall()]
