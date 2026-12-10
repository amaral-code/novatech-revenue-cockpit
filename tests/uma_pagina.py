"""Roda uma página sozinha no AppTest: session_state traz usuario, filtro e pagina."""
import streamlit as st

from cockpit import paginas

paginas.PAGINAS[st.session_state["pagina"]]()
