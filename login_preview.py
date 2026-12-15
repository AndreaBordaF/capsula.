import streamlit as st

from views.auth_layout import mostrar_auth_layout

st.set_page_config(
    page_title="Capsula | Acceso",
    page_icon="🟠",
    layout="wide",
    initial_sidebar_state="collapsed"
)

mostrar_auth_layout()