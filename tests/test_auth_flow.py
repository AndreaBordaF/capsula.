import os
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


APP = str(Path(__file__).resolve().parents[1] / "app.py")


class AuthFlowTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {"DATABASE_URL": "postgresql://fake", "GROQ_API_KEY": "test-key"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.init = patch("db.init_db")
        self.init.start()
        self.addCleanup(self.init.stop)

    def test_login_candidate_and_logout(self):
        with patch("db.login_candidate", return_value=12) as login, patch("db.candidate_cv", return_value=""), patch(
            "db.public_vacancies", return_value=[]
        ):
            app = AppTest.from_file(APP).run(timeout=10)
            self.assertFalse(app.exception)
            app.text_input[0].set_value("persona@example.com")
            app.text_input[1].set_value("clave-segura")
            app.form_submit_button[0].click().run()
            self.assertFalse(app.exception)
            login.assert_called_once_with("postgresql://fake", "persona@example.com", "clave-segura")
            self.assertEqual(app.session_state["candidate_id"], 12)
            self.assertTrue(any("Descubrir vacantes" in title.value for title in app.subheader))
            app.sidebar.button[0].click().run()
            self.assertFalse(app.exception)
            self.assertIsNone(app.session_state.get("candidate_id"))
            self.assertTrue(any("Bienvenido" in title.value for title in app.title))

    def test_register_candidate_without_cv(self):
        with patch("db.register_candidate", return_value=4) as register, patch(
            "db.candidate_cv", return_value=""
        ), patch("db.public_vacancies", return_value=[]):
            app = AppTest.from_file(APP).run(timeout=10)
            next(button for button in app.button if button.label == "Crear una cuenta").click().run()
            next(button for button in app.button if button.label == "Soy candidato").click().run()
            for widget, value in zip(app.text_input, ["Ana", "Pérez", "ana@example.com", "clave-segura", "clave-segura"]):
                widget.set_value(value)
            app.form_submit_button[0].click().run()
            self.assertFalse(app.exception)
            register.assert_called_once_with("postgresql://fake", "Ana Pérez", "ana@example.com", "", "clave-segura")
            self.assertEqual(app.session_state["candidate_id"], 4)

    def test_register_employer_without_rut(self):
        with patch("db.register_employer", return_value=8) as register, patch(
            "db.base_exercises", return_value=[]
        ), patch("db.employer_vacancies", return_value=[]):
            app = AppTest.from_file(APP).run(timeout=10)
            next(button for button in app.button if button.label == "Crear una cuenta").click().run()
            next(button for button in app.button if button.label == "Soy empleador").click().run()
            for widget, value in zip(
                app.text_input, ["Empresa", "", "Representante", "empresa@example.com", "clave-segura", "clave-segura"]
            ):
                widget.set_value(value)
            app.form_submit_button[0].click().run()
            self.assertFalse(app.exception)
            register.assert_called_once_with(
                "postgresql://fake", "Empresa", "empresa@example.com", "clave-segura",
                rut="", representative="Representante"
            )
            self.assertEqual(app.session_state["employer_id"], 8)


if __name__ == "__main__":
    unittest.main()
