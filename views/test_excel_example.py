import io
import json
import time
from datetime import datetime
from typing import Any, Dict, List, Tuple

import openpyxl
from openpyxl.utils import get_column_letter
from openpyxl.utils.exceptions import InvalidFileException
import pandas as pd
import streamlit as st

import ai

DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"

# ---------------------------------------------------------------------------
# Banco de ejercicios (Contabilidad + Excel)
# ---------------------------------------------------------------------------
EXERCISES: Dict[str, Dict[str, Any]] = {
    "conciliacion_iva_ventas": {
        "title": "Conciliación de Ventas, Descuentos e IVA (19%)",
        "role": "Analista Contable / Control de Gestión",
        "time_limit_sec": 15 * 60,
        "brief": (
            "Completa en la hoja 'Resolucion' las columnas vacías (Subtotal, "
            "Descuento_Monto, Neto, IVA_19 y Total_Bruto) y el bloque 'RESUMEN VALIDAS'. "
            "Las facturas con Estado 'ANULADA' no deben aportar a IVA_19 ni a los totales válidos."
        ),
        "rows": [
            ("F-1001", "Comercial Andes Ltda.", "VALIDA", 12, 45000, 0.10),
            ("F-1002", "Servicios Sur SpA", "VALIDA", 5, 120000, 0.00),
            ("F-1003", "Distribuidora Norte S.A.", "ANULADA", 8, 85000, 0.05),
            ("F-1004", "Retail Pacífico Ltda.", "VALIDA", 20, 18500, 0.15),
            ("F-1005", "Logística Centro SpA", "VALIDA", 3, 210000, 0.05),
            ("F-1006", "Comercial Andes Ltda.", "VALIDA", 10, 45000, 0.10),
        ],
    },
    "control_costos_margen": {
        "title": "Costo Unitario Ponderado, Margen Bruto y Punto de Equilibrio",
        "role": "Contador / Analista Financiero",
        "time_limit_sec": 20 * 60,
        "brief": (
            "En la hoja 'Resolucion', calcula Costo_Total en cada lote y completa "
            "todos los indicadores de la tabla inferior usando fórmulas dinámicas de Excel."
        ),
        "fixed_costs": 2400000,
        "avg_sale_price": 35000,
        "rows": [
            ("L-01", "Materia Prima A", 150, 14200),
            ("L-02", "Materia Prima A", 200, 15800),
            ("L-03", "Materia Prima A", 100, 16500),
            ("L-04", "Materia Prima A", 250, 14900),
        ],
    },
}


# ---------------------------------------------------------------------------
# Plantilla descargable, snapshot de datos base y solución esperada
# ---------------------------------------------------------------------------
def build_template_and_answer_key(
    exercise_key: str,
) -> Tuple[bytes, Dict[str, Dict[str, Any]], Dict[str, Any]]:
    wb_tpl = openpyxl.Workbook()
    ws_inst = wb_tpl.active
    ws_inst.title = "Instrucciones"
    ws_res = wb_tpl.create_sheet(title="Resolucion")

    ex = EXERCISES[exercise_key]
    ws_inst["A1"] = "EVALUACIÓN PRÁCTICA DE CONTABILIDAD Y EXCEL"
    ws_inst["A2"] = f"Ejercicio: {ex['title']}"
    ws_inst["A3"] = f"Rol: {ex['role']}"
    ws_inst["A4"] = "Instrucciones:"
    ws_inst["A5"] = "1. Resuelve directamente en la pestaña 'Resolucion' de este mismo archivo."
    ws_inst["A6"] = "2. Usa fórmulas de Excel (por ejemplo: =D2*E2, =SUM(...), =SUMIFS(...))."
    ws_inst["A7"] = "3. No modifiques los datos originales entregados y guarda el archivo (.xlsx)."

    answer_key: Dict[str, Dict[str, Any]] = {}
    base_inputs: Dict[str, Any] = {}

    if exercise_key == "conciliacion_iva_ventas":
        headers = [
            "Factura",
            "Cliente",
            "Estado",
            "Cantidad",
            "Precio_Unitario",
            "Desc_Pct",
            "Subtotal",
            "Descuento_Monto",
            "Neto",
            "IVA_19",
            "Total_Bruto",
        ]
        ws_res.append(headers)

        data_start = 2
        for idx, (fac, cli, est, cant, pu, desc) in enumerate(ex["rows"], start=data_start):
            base_row = [fac, cli, est, cant, pu, desc]
            ws_res.append(base_row + [None, None, None, None, None])

            for col_i, val in enumerate(base_row, start=1):
                coord_in = f"{get_column_letter(col_i)}{idx}"
                base_inputs[coord_in] = val

            subtotal_val = cant * pu
            desc_val = subtotal_val * desc
            neto_val = subtotal_val - desc_val
            iva_val = neto_val * 0.19 if est == "VALIDA" else 0.0
            bruto_val = neto_val + iva_val

            answer_key[f"G{idx}"] = {
                "label": f"{fac} - Subtotal",
                "expected_value": subtotal_val,
                "formula_hint": f"=D{idx}*E{idx}",
            }
            answer_key[f"H{idx}"] = {
                "label": f"{fac} - Descuento_Monto",
                "expected_value": desc_val,
                "formula_hint": f"=G{idx}*F{idx}",
            }
            answer_key[f"I{idx}"] = {
                "label": f"{fac} - Neto",
                "expected_value": neto_val,
                "formula_hint": f"=G{idx}-H{idx}",
            }
            answer_key[f"J{idx}"] = {
                "label": f"{fac} - IVA_19",
                "expected_value": iva_val,
                "formula_hint": f'=IF(C{idx}="VALIDA",I{idx}*0.19,0)',
            }
            answer_key[f"K{idx}"] = {
                "label": f"{fac} - Total_Bruto",
                "expected_value": bruto_val,
                "formula_hint": f"=I{idx}+J{idx}",
            }

        data_end = data_start + len(ex["rows"]) - 1
        sum_row = data_end + 2

        valid_rows = [r for r in ex["rows"] if r[2] == "VALIDA"]
        exp_neto_valid = sum((r[3] * r[4]) * (1 - r[5]) for r in valid_rows)
        exp_iva_valid = sum(((r[3] * r[4]) * (1 - r[5])) * 0.19 for r in valid_rows)
        exp_bruto_valid = exp_neto_valid + exp_iva_valid

        ws_res[f"A{sum_row}"] = "RESUMEN VALIDAS"
        ws_res[f"A{sum_row + 1}"] = "Total Neto Válido"
        ws_res[f"A{sum_row + 2}"] = "Total IVA 19% Válido"
        ws_res[f"A{sum_row + 3}"] = "Total Bruto Válido"

        answer_key[f"B{sum_row + 1}"] = {
            "label": "Total Neto Válido",
            "expected_value": exp_neto_valid,
            "formula_hint": f'=SUMIFS(I{data_start}:I{data_end},C{data_start}:C{data_end},"VALIDA")',
        }
        answer_key[f"B{sum_row + 2}"] = {
            "label": "Total IVA 19% Válido",
            "expected_value": exp_iva_valid,
            "formula_hint": f'=SUMIFS(J{data_start}:J{data_end},C{data_start}:C{data_end},"VALIDA")',
        }
        answer_key[f"B{sum_row + 3}"] = {
            "label": "Total Bruto Válido",
            "expected_value": exp_bruto_valid,
            "formula_hint": f'=SUMIFS(K{data_start}:K{data_end},C{data_start}:C{data_end},"VALIDA")',
        }

    elif exercise_key == "control_costos_margen":
        ws_res["A1"] = "Parámetros del mes"
        ws_res["A2"] = "Costos Fijos Mensuales"
        ws_res["B2"] = ex["fixed_costs"]
        ws_res["A3"] = "Precio Venta Promedio Unitario"
        ws_res["B3"] = ex["avg_sale_price"]

        base_inputs["B2"] = ex["fixed_costs"]
        base_inputs["B3"] = ex["avg_sale_price"]

        headers = ["Lote", "Insumo", "Unidades", "Costo_Unitario", "Costo_Total"]
        header_row = 5
        for col_idx, h in enumerate(headers, start=1):
            ws_res[f"{get_column_letter(col_idx)}{header_row}"] = h

        r_start = 6
        for i, (lote, ins, und, cu) in enumerate(ex["rows"], start=r_start):
            ws_res[f"A{i}"] = lote
            ws_res[f"B{i}"] = ins
            ws_res[f"C{i}"] = und
            ws_res[f"D{i}"] = cu
            ws_res[f"E{i}"] = None

            base_inputs[f"A{i}"] = lote
            base_inputs[f"B{i}"] = ins
            base_inputs[f"C{i}"] = und
            base_inputs[f"D{i}"] = cu

            answer_key[f"E{i}"] = {
                "label": f"{lote} - Costo_Total",
                "expected_value": und * cu,
                "formula_hint": f"=C{i}*D{i}",
            }

        r_end = r_start + len(ex["rows"]) - 1
        tot_und = sum(r[2] for r in ex["rows"])
        tot_cost = sum(r[2] * r[3] for r in ex["rows"])
        w_avg_cost = tot_cost / tot_und
        margin_u = ex["avg_sale_price"] - w_avg_cost
        margin_pct = margin_u / ex["avg_sale_price"]
        breakeven = ex["fixed_costs"] / margin_u

        kpi_start = 11
        ws_res[f"A{kpi_start}"] = "Indicadores"
        ws_res[f"A{kpi_start + 1}"] = "Total Unidades"
        ws_res[f"A{kpi_start + 2}"] = "Costo Total Insumos"
        ws_res[f"A{kpi_start + 3}"] = "Costo Unitario Ponderado"
        ws_res[f"A{kpi_start + 4}"] = "Margen Bruto Unitario ($)"
        ws_res[f"A{kpi_start + 5}"] = "Margen Bruto Unitario (%)"
        ws_res[f"A{kpi_start + 6}"] = "Punto de Equilibrio (Unidades)"

        answer_key[f"B{kpi_start + 1}"] = {
            "label": "Total Unidades",
            "expected_value": tot_und,
            "formula_hint": f"=SUM(C{r_start}:C{r_end})",
        }
        answer_key[f"B{kpi_start + 2}"] = {
            "label": "Costo Total Insumos",
            "expected_value": tot_cost,
            "formula_hint": f"=SUM(E{r_start}:E{r_end})",
        }
        answer_key[f"B{kpi_start + 3}"] = {
            "label": "Costo Unitario Ponderado",
            "expected_value": w_avg_cost,
            "formula_hint": f"=B{kpi_start + 2}/B{kpi_start + 1}",
        }
        answer_key[f"B{kpi_start + 4}"] = {
            "label": "Margen Bruto Unitario ($)",
            "expected_value": margin_u,
            "formula_hint": f"=B3-B{kpi_start + 3}",
        }
        answer_key[f"B{kpi_start + 5}"] = {
            "label": "Margen Bruto Unitario (%)",
            "expected_value": margin_pct,
            "formula_hint": f"=B{kpi_start + 4}/B3",
        }
        answer_key[f"B{kpi_start + 6}"] = {
            "label": "Punto de Equilibrio (Unidades)",
            "expected_value": breakeven,
            "formula_hint": f"=B2/B{kpi_start + 4}",
        }

    ws_meta = wb_tpl.create_sheet(title="_Meta")
    ws_meta["A1"] = "exercise_key"
    ws_meta["B1"] = exercise_key
    ws_meta["A2"] = "base_inputs_json"
    ws_meta["B2"] = json.dumps(base_inputs)
    ws_meta.sheet_state = "hidden"

    out_tpl = io.BytesIO()
    wb_tpl.save(out_tpl)
    return out_tpl.getvalue(), answer_key, base_inputs


# ---------------------------------------------------------------------------
# Auditoría celda por celda + detección de alteración de datos originales
# ---------------------------------------------------------------------------
def _values_match(a: Any, b: Any) -> bool:
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    try:
        return abs(float(a) - float(b)) <= 1e-6
    except (TypeError, ValueError):
        return str(a).strip() == str(b).strip()


def audit_uploaded_workbook(
    file_bytes: bytes,
    answer_key: Dict[str, Dict[str, Any]],
    fallback_base_inputs: Dict[str, Any],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], str | None, bool]:
    wb_f = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=False)
    wb_v = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)

    detected_key = None
    expected_inputs = fallback_base_inputs

    if "_Meta" in wb_v.sheetnames:
        detected_key = wb_v["_Meta"]["B1"].value
        # La hoja _Meta es editable por el candidato: nunca se usa como fuente de verdad.

    if "Resolucion" not in wb_f.sheetnames:
        return [], [], detected_key, False

    ws_f = wb_f["Resolucion"]
    ws_v = wb_v["Resolucion"]

    tampered_cells: List[Dict[str, Any]] = []
    for coord, orig_val in expected_inputs.items():
        current_val = ws_f[coord].value
        if not _values_match(current_val, orig_val):
            tampered_cells.append(
                {
                    "celda": coord,
                    "valor_original": orig_val,
                    "valor_actual": current_val,
                }
            )

    audit_rows: List[Dict[str, Any]] = []
    for coord, spec in answer_key.items():
        raw_f = ws_f[coord].value
        cached_v = ws_v[coord].value

        has_formula = isinstance(raw_f, str) and raw_f.startswith("=")
        user_val = cached_v if cached_v is not None else (None if has_formula else raw_f)

        expected_val = spec["expected_value"]
        is_correct = False
        error_reason = ""

        if user_val is None:
            error_reason = "Celda vacía / sin resolver"
        elif isinstance(user_val, str) and user_val.startswith("#"):
            error_reason = f"Error de Excel en celda ({user_val})"
        else:
            try:
                num_user = float(user_val)
                num_exp = float(expected_val)
                if abs(num_user - num_exp) <= max(1e-2, abs(num_exp) * 1e-4):
                    is_correct = True
                else:
                    error_reason = f"Esperado: {num_exp:,.4f} | Obtenido: {num_user:,.4f}"
            except (TypeError, ValueError):
                error_reason = f"Tipo inesperado ({user_val}); esperado {expected_val}"

        audit_rows.append(
            {
                "celda": coord,
                "concepto": spec["label"],
                "estado": "OK" if is_correct else "ERROR",
                "usa_formula": "Sí" if has_formula else "No (valor fijo/vacío)",
                "formula_usuario": raw_f if has_formula else "-",
                "valor_usuario": user_val,
                "valor_esperado": expected_val,
                "formula_sugerida": spec["formula_hint"],
                "detalle_error": error_reason,
            }
        )

    return audit_rows, tampered_cells, detected_key, True


# ---------------------------------------------------------------------------
# Llamada a Groq
# ---------------------------------------------------------------------------
def generate_groq_feedback(
    api_key: str,
    model_name: str,
    exercise_key: str,
    elapsed_sec: int,
    limit_sec: int,
    audit_rows: List[Dict[str, Any]],
    tampered_cells: List[Dict[str, Any]],
) -> str:
    client = ai.client(api_key, "https://api.groq.com/openai/v1")
    ex = EXERCISES[exercise_key]

    correct_count = sum(1 for r in audit_rows if r["estado"] == "OK")
    total_count = len(audit_rows)
    errors_only = [r for r in audit_rows if r["estado"] != "OK"]

    mins, secs = divmod(elapsed_sec, 60)
    lim_mins = limit_sec // 60

    audit_table_text = "\n".join(
        f"- Celda {r['celda']} ({r['concepto']}): {r['estado']} | "
        f"Usa fórmula: {r['usa_formula']} | Fórmula usuario: {r['formula_usuario']} | "
        f"Valor usuario: {r['valor_usuario']} | Valor esperado: {r['valor_esperado']} | "
        f"Fórmula sugerida: {r['formula_sugerida']} | Observación: {r['detalle_error'] or 'Correcto'}"
        for r in audit_rows
    )

    tampered_text = (
        "\n".join(
            f"- Celda {t['celda']}: original={t['valor_original']} -> actual={t['valor_actual']}"
            for t in tampered_cells
        )
        if tampered_cells
        else "Ninguna celda de datos originales fue alterada."
    )

    system_prompt = (
        "Eres un auditor contable y formador de Excel. Recibirás una auditoría celda por celda "
        "de un archivo Excel resuelto por un usuario, junto con un chequeo de integridad de datos base. "
        "Explica con precisión dónde están los errores, por qué ocurrieron, qué está bien y cómo mejorar. "
        "Responde en español, de forma clara y estructurada."
    )

    user_prompt = f"""
Ejercicio: **{ex['title']}** ({ex['role']})
Celdas correctas: **{correct_count} de {total_count}** (Errores/pendientes: **{len(errors_only)}**)
Tiempo empleado: **{mins:02d}:{secs:02d}** (Límite: **{lim_mins:02d}:00**)

### Integridad de datos originales
{tampered_text}

### Auditoría celda por celda de la pestaña 'Resolucion'
{audit_table_text}

### Secciones requeridas en tu respuesta:
1. **Resumen del diagnóstico** (puntaje estimado, aciertos vs. errores, integridad de datos base y manejo del tiempo).
2. **Dónde están los errores y por qué fallaron** (celda por celda cada error o celda sin fórmula, qué falló a nivel contable o de Excel y cuál es la fórmula correcta).
3. **Lo que sí se hizo bien** (celdas o fórmulas correctas).
4. **Cómo mejorar** (pasos prácticos para mejorar precisión y velocidad).
"""

    resp = client.chat.completions.create(
        model=model_name,
        temperature=0.2,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    return resp.choices[0].message.content or "Sin respuesta de Groq."


# ---------------------------------------------------------------------------
# Construcción de reporte descargable (.md / .txt)
# ---------------------------------------------------------------------------
def build_report_markdown(
    exercise_title: str,
    timestamp_str: str,
    elapsed_sec: int,
    audit_rows: List[Dict[str, Any]],
    tampered_cells: List[Dict[str, Any]],
    feedback_markdown: str,
) -> str:
    mins, secs = divmod(elapsed_sec, 60)
    ok_n = sum(1 for r in audit_rows if r["estado"] == "OK")

    lines = [
        f"# Reporte de Evaluación Contable y Excel: {exercise_title}",
        f"- **Fecha y hora:** {timestamp_str}",
        f"- **Tiempo empleado:** {mins:02d}:{secs:02d}",
        f"- **Celdas correctas:** {ok_n} / {len(audit_rows)}",
        f"- **Celdas de datos originales alteradas:** {len(tampered_cells)}",
        "",
        "## Retroalimentación detallada",
        feedback_markdown,
        "",
        "## Auditoría técnica celda por celda",
    ]
    for r in audit_rows:
        lines.append(
            f"- **{r['celda']} ({r['concepto']})**: {r['estado']} | "
            f"Fórmula: `{r['formula_usuario']}` | Valor: `{r['valor_usuario']}` | "
            f"Esperado: `{r['valor_esperado']}` | Sugerida: `{r['formula_sugerida']}`"
        )
    return "\n".join(lines)


def _start_clock(key):
    clock = st.session_state[key]
    if clock["start"] is None:
        clock["start"] = time.time() - clock["elapsed"]


def _pause_clock(key):
    clock = st.session_state[key]
    if clock["start"] is not None:
        clock["elapsed"] = max(0, int(time.time() - clock["start"]))
        clock["start"] = None


def _reset_clock(key):
    st.session_state[key] = {"start": None, "elapsed": 0, "report": None}


def _elapsed(key):
    clock = st.session_state[key]
    return max(0, int(time.time() - clock["start"])) if clock["start"] is not None else clock["elapsed"]


def mostrar_test_excel(exercise, candidate_id, vacancy_id, save_attempt, api_key=None, model=None):
    """Presenta solo el caso asignado por la vacante; guarda el resultado en la postulación."""
    case_key = exercise["excel_case"]
    if case_key not in EXERCISES:
        st.error("El caso Excel de esta vacante no está disponible.")
        return

    ex = EXERCISES[case_key]
    prefix = f"excel_{candidate_id}_{vacancy_id}_{exercise['id']}"
    clock_key = f"{prefix}_clock"
    if clock_key not in st.session_state:
        _reset_clock(clock_key)

    st.title(ex["title"])
    st.caption(f"{ex['role']} · Límite orientativo: {ex['time_limit_sec'] // 60} minutos")

    @st.fragment(run_every=1 if st.session_state[clock_key]["start"] is not None else None)
    def timer_box():
        elapsed = _elapsed(clock_key)
        remaining = ex["time_limit_sec"] - elapsed
        c1, c2 = st.columns(2)
        c1.metric("Tiempo", f"{elapsed // 60:02d}:{elapsed % 60:02d}")
        c2.metric(
            "Restante" if remaining >= 0 else "Extra",
            f"{abs(remaining) // 60:02d}:{abs(remaining) % 60:02d}",
        )

    timer_box()
    b1, b2, b3 = st.columns(3)
    b1.button("Iniciar", key=f"{prefix}_start", on_click=_start_clock, args=(clock_key,), width="stretch")
    b2.button("Pausar", key=f"{prefix}_pause", on_click=_pause_clock, args=(clock_key,), width="stretch")
    b3.button("Reiniciar", key=f"{prefix}_reset", on_click=_reset_clock, args=(clock_key,), width="stretch")

    template_bytes, answer_key, base_inputs = build_template_and_answer_key(case_key)
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("1. Descarga el Excel y trabájalo")
        st.write(ex["brief"])
        st.info("Antes de subirlo, abre el archivo en Excel o LibreOffice, recalcula las fórmulas y guárdalo.")
        st.download_button(
            "Descargar plantilla (.xlsx)", template_bytes, file_name=f"{case_key}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key=f"{prefix}_download", on_click=_start_clock, args=(clock_key,), width="stretch",
        )
    with right:
        st.subheader("2. Sube el archivo resuelto")
        uploaded = st.file_uploader("Sube tu archivo .xlsx resuelto", type=["xlsx"], key=f"{prefix}_upload")

    if uploaded is not None:
        if uploaded.size > 5 * 1024 * 1024:
            st.error("El archivo no puede superar 5 MB.")
            return
        try:
            audit_rows, tampered_cells, meta_key, sheet_ok = audit_uploaded_workbook(
                uploaded.getvalue(), answer_key, base_inputs
            )
        except (ValueError, OSError, KeyError, InvalidFileException):
            st.error("No se pudo leer el archivo Excel. Sube un .xlsx válido.")
            return
        if meta_key != case_key:
            st.error("La plantilla no corresponde a este ejercicio o le falta su identificación.")
            return
        if not sheet_ok:
            st.error("No se encontró la pestaña 'Resolucion'.")
            return
        if tampered_cells:
            st.error("Se modificaron datos originales de la plantilla. Descarga una nueva y vuelve a intentarlo.")
            return

        st.dataframe(
            pd.DataFrame(audit_rows), hide_index=True,
            alt="Auditoría de las celdas resueltas y errores del ejercicio Excel",
        )
        uncached = [row for row in audit_rows if row["formula_usuario"] != "-" and row["valor_usuario"] is None]
        if uncached:
            st.warning("Hay fórmulas sin valor calculado. Recalcula el archivo en Excel o LibreOffice y guárdalo.")
            return

        if st.button("Evaluar y guardar intento", type="primary", key=f"{prefix}_evaluate", width="stretch"):
            _pause_clock(clock_key)
            elapsed = _elapsed(clock_key)
            correct = sum(1 for row in audit_rows if row["estado"] == "OK" and row["usa_formula"] == "Sí")
            score = round(100 * correct / len(audit_rows), 2)
            feedback = (
                f"Correctas con fórmula: {correct} de {len(audit_rows)}. "
                "Las respuestas fijas no cuentan como fórmulas válidas."
            )
            if api_key:
                try:
                    feedback = generate_groq_feedback(
                        api_key, model or DEFAULT_GROQ_MODEL, case_key, elapsed,
                        ex["time_limit_sec"], audit_rows, tampered_cells,
                    )
                except Exception:
                    st.warning("Groq no respondió; se guardará la evaluación objetiva de las celdas.")
            answer = json.dumps({
                "tipo": "excel", "caso": case_key, "correctas": correct,
                "total": len(audit_rows), "puntaje": score,
                "resumen": f"{correct}/{len(audit_rows)} celdas correctas con fórmula",
            }, ensure_ascii=False)
            try:
                attempt = save_attempt(exercise["id"], answer)
            except Exception as exc:
                st.error(f"No se pudo guardar el intento: {exc}")
                return
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            st.session_state[clock_key]["report"] = {
                "time": now_str, "elapsed": elapsed, "feedback": feedback,
                "report_md": build_report_markdown(
                    ex["title"], now_str, elapsed, audit_rows, tampered_cells, feedback
                ),
            }
            st.success(f"Intento #{attempt} guardado. Puntaje Excel: {score}/100.")

    result = st.session_state[clock_key]["report"]
    if result:
        st.divider()
        st.subheader("3. Retroalimentación y detección de errores")
        st.caption(f"Evaluado el {result['time']}")
        st.download_button(
            "Descargar reporte (.md)", result["report_md"].encode("utf-8"),
            file_name=f"evaluacion_{case_key}.md", mime="text/markdown",
            key=f"{prefix}_report", width="stretch",
        )
        st.markdown(result["feedback"])
