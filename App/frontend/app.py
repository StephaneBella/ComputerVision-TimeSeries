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


# ------------------------
import hashlib, os, subprocess, sys, time
import requests

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"


def backend_code_version() -> str:
    """Empreinte du code du backend : change à chaque push qui modifie un fichier .py du backend."""
    h = hashlib.sha1()
    for f in sorted(BACKEND_DIR.rglob("*.py")):
        if "__pycache__" not in f.parts:
            h.update(f.read_bytes())
    return h.hexdigest()


@st.cache_resource
def _backend_registry() -> dict:
    return {}


@st.cache_resource(show_spinner="Démarrage du serveur d'analyse…")
def start_embedded_backend(code_version: str):
    # Après un push, l'ancien serveur Django tourne encore avec l'ancien code : on l'arrête d'abord.
    registry = _backend_registry()
    old = registry.get("proc")
    if old is not None and old.poll() is None:
        old.terminate()
        try:
            old.wait(timeout=15)
        except subprocess.TimeoutExpired:
            old.kill()
    env = {**os.environ, "DJANGO_ALLOWED_HOSTS": "127.0.0.1,localhost"}
    result = subprocess.run([sys.executable, "manage.py", "migrate", "--noinput"],
                            cwd=BACKEND_DIR, env=env, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stdout, result.stderr, flush=True)          # visible dans les logs Streamlit Cloud
        st.error("Le serveur d'analyse n'a pas pu démarrer.", icon=":material/error:")
        st.code(result.stderr[-3000:] or result.stdout[-3000:])
        st.stop()
    proc = subprocess.Popen([sys.executable, "manage.py", "runserver", "127.0.0.1:8080", "--noreload", "--insecure"],
                            cwd=BACKEND_DIR, env=env)
    registry["proc"] = proc
    for _ in range(90):                       # jusqu'à 90 s pour démarrer
        try:
            requests.get(f"{api.API_URL}/api/health/", timeout=2)
            return proc
        except requests.RequestException:
            time.sleep(1)
    return proc

if os.getenv("OGT_EMBEDDED_BACKEND") == "1":
    start_embedded_backend(backend_code_version())
# ------------------------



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
