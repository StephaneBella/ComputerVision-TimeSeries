"""
Oryza Global Trading — plateforme interne (frontend Streamlit).

Lancement :  streamlit run app.py
Backend   :  variable d'environnement OGT_API_URL (défaut http://127.0.0.1:8080)
"""
from pathlib import Path

import streamlit as st

from lib import api, ui

ASSETS = Path(__file__).parent / "assets"

st.set_page_config(
    page_title="Oryza Global Trading",
    page_icon=":material/grass:",
    layout="wide",
    initial_sidebar_state="collapsed",
    menu_items={"Get help": None, "Report a bug": None,
                "About": "**Oryza Global Trading** — plateforme interne RiceScan & Market Desk."},
)
ui.apply_style()
st.logo(str(ASSETS / "logo_light.svg"), size="large", icon_image=str(ASSETS / "icon.svg"))

# Navigation par onglets en haut de page (plus de sidebar)
page = st.navigation(
    [
        st.Page("views/home.py", title="Accueil", icon=":material/home:", default=True),
        st.Page("views/rice_single.py", title="Analyser un grain", icon=":material/center_focus_strong:"),
        st.Page("views/rice_batch.py", title="Contrôler un lot", icon=":material/inventory_2:"),
        st.Page("views/market_forecast.py", title="Prévision NVIDIA", icon=":material/candlestick_chart:"),
        st.Page("views/history.py", title="Historique", icon=":material/history:"),
    ],
    position="top",
)


def backend_unreachable() -> bool:
    try:
        api.health()
        return False
    except api.ApiError:
        return True


if backend_unreachable():
    st.error(f"Le serveur de l'application ({api.API_URL}) ne répond pas. Les analyses et prévisions sont "
             "indisponibles tant qu'il n'est pas démarré.", icon=":material/cloud_off:")

page.run()
