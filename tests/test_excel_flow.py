import io
import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

import openpyxl
from streamlit.testing.v1 import AppTest

import ai
from views.test_excel_example import EXERCISES, audit_uploaded_workbook, build_template_and_answer_key


APP = str(Path(__file__).resolve().parents[1] / "app.py")
EXCEL = {
    "id": 33, "titulo": EXERCISES["conciliacion_iva_ventas"]["title"],
    "enunciado": EXERCISES["conciliacion_iva_ventas"]["brief"],
    "criterios": "Resolver en Excel", "categoria": "excel", "excel_case": "conciliacion_iva_ventas",
}


class ExcelFlowTests(unittest.TestCase):
    def test_templates_and_audit_detect_tampered_inputs(self):
        for case in EXERCISES:
            template, answers, inputs = build_template_and_answer_key(case)
            rows, tampered, key, sheet_ok = audit_uploaded_workbook(template, answers, inputs)
            self.assertTrue(sheet_ok)
            self.assertEqual(key, case)
            self.assertFalse(tampered)
            self.assertEqual(len(rows), len(answers))

            wb = openpyxl.load_workbook(io.BytesIO(template))
            coord = next(iter(inputs))
            wb["Resolucion"][coord] = "alterado"
            # Alterar también _Meta nunca puede convertir un dato modificado en legítimo.
            wb["_Meta"]["B2"] = json.dumps({coord: "alterado"})
            stream = io.BytesIO()
            wb.save(stream)
            _, tampered, _, _ = audit_uploaded_workbook(stream.getvalue(), answers, inputs)
            self.assertEqual(tampered[0]["celda"], coord)

    def test_excel_only_does_not_require_ai(self):
        result = json.dumps({
            "tipo": "excel", "caso": EXCEL["excel_case"],
            "correctas": 12, "total": 33, "puntaje": 36.36, "resumen": "12/33 celdas",
        })
        feedback, score = ai.evaluate_mixed(None, [EXCEL], {"33": result}, {"33": 1})
        self.assertEqual(score, 36.36)
        self.assertEqual(feedback["ejercicios"][0]["ejercicio"], EXCEL["titulo"])

    def test_mixed_vacancy_averages_excel_and_text_scores(self):
        result = json.dumps({
            "tipo": "excel", "caso": EXCEL["excel_case"],
            "correctas": 12, "total": 33, "puntaje": 40, "resumen": "Excel completado",
        })
        text = {"id": 34, "titulo": "SQL", "categoria": "sql"}
        config = ai.AIConfig("groq", "test-key", "test-model", "https://example.invalid")
        text_feedback = {"ejercicios": [{"ejercicio": "SQL", "puntaje": 80, "resumen": "SQL completado"}], "resumen": ""}
        with patch("ai.evaluate", return_value=(text_feedback, 80)) as evaluate:
            feedback, score = ai.evaluate_mixed(config, [text, EXCEL], {"33": result, "34": "SELECT 1"}, {"33": 1, "34": 1})
        self.assertEqual(score, 60)
        self.assertEqual(len(feedback["ejercicios"]), 2)
        evaluate.assert_called_once()

    def test_candidate_opens_only_assigned_excel_case(self):
        vacancy = {"id": 7, "titulo": "Analista", "requisitos": "Excel", "descripcion": "Excel"}
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://fake", "GROQ_API_KEY": ""}):
            with patch("db.init_db"), patch("db.candidate_cv", return_value=""), patch(
                "db.public_vacancies", return_value=[vacancy]
            ), patch("db.vacancy_exercises", return_value=[EXCEL]), patch(
                "db.draft", return_value={"estado": "borrador", "respuestas": {}, "intentos": {}}
            ):
                app = AppTest.from_file(APP, default_timeout=15)
                app.session_state["candidate_id"] = 9
                app.run()
                self.assertFalse(app.exception)
                self.assertFalse(app.text_area)
                next(button for button in app.button if button.label == "Resolver prueba Excel").click().run()
                self.assertFalse(app.exception)
                self.assertTrue(any(str(EXCEL["titulo"]) in title.value for title in app.title))
                self.assertTrue(app.file_uploader)
                self.assertFalse(app.text_area)
                next(button for button in app.button if button.label == "Volver a las vacantes").click().run()
                self.assertFalse(app.exception)
                self.assertIsNone(app.session_state.get("active_excel"))

    def test_excel_upload_saves_objective_attempt_without_groq(self):
        template, _, _ = build_template_and_answer_key(str(EXCEL["excel_case"]))
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://fake", "GROQ_API_KEY": ""}):
            with patch("db.init_db"), patch("db.vacancy_exercises", return_value=[EXCEL]), patch(
                "db.draft", return_value={"estado": "borrador", "respuestas": {}, "intentos": {}}
            ), patch("db.save_attempt", return_value=1) as save:
                app = AppTest.from_file(APP, default_timeout=15)
                app.session_state["candidate_id"] = 9
                app.session_state["active_excel"] = (7, 33)
                app.run()
                app.file_uploader[0].upload("solucion.xlsx", template).run()
                self.assertFalse(app.exception)
                next(button for button in app.button if button.label == "Evaluar y guardar intento").click().run()
                self.assertFalse(app.exception)
                self.assertTrue(app.success)
                self.assertEqual(save.call_args.args[:4], ("postgresql://fake", 9, 7, 33))
                self.assertEqual(json.loads(save.call_args.args[4])["tipo"], "excel")


if __name__ == "__main__":
    unittest.main()
