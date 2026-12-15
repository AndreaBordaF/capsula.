import streamlit as st

from ui.candidato.dashboard import mostrar_dashboard_candidato

st.set_page_config(
    page_title="Capsula | Mi espacio",
    page_icon="🟠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Vista previa del dashboard
mostrar_dashboard_candidato()