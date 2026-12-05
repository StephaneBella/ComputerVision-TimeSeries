import base64

import streamlit as st

from lib import api, charts, ui

NO_DECLARED = "Je ne sais pas / pas de contrôle"

ui.page_header(
    "Analyser un grain",
    "Déposez la photo d'un grain : l'application reconnaît sa variété.",
    eyebrow="Contrôle qualité",
)

try:
    catalog = api.rice_models()
except api.ApiError as e:
    st.error(e.message, icon=":material/error:")
    st.stop()

models = {m["name"]: m for m in catalog["models"] if m["available"]}
if not models:
    st.error("Le service d'analyse n'est pas disponible pour le moment.", icon=":material/error:")
    st.stop()
names = list(models)
default_idx = names.index(catalog["default_model"]) if catalog["default_model"] in names else 0

# ---- Formulaire -------------------------------------------------------------
with st.form("single_form", border=False):
    col_img, col_opts = st.columns([3, 2], gap="large")
    with col_img:
        image = st.file_uploader("① Photo du grain", type=["jpg", "jpeg", "png", "bmp", "webp"],
                                 help="Un seul grain, entier, sur fond sombre.")
    with col_opts:
        declared = st.selectbox("② Variété annoncée par le fournisseur (facultatif)",
                                [NO_DECLARED] + catalog["classes"])
        with st.expander("Options avancées"):
            model = st.selectbox("Modèle d'analyse", names, index=default_idx,
                                 format_func=lambda n: models[n]["label"])
            explain = st.toggle("Afficher la carte d'attention", value=True)
            lot = st.text_input("Référence du lot")
            supplier = st.text_input("Fournisseur")
            operator = st.text_input("Analyste")
        submitted = st.form_submit_button("Analyser le grain", type="primary", icon=":material/search:",
                                          width="stretch")

if submitted:
    if image is None:
        st.warning("Ajoutez d'abord la photo d'un grain.", icon=":material/warning:")
    else:
        try:
            with st.spinner("Analyse en cours…"):
                result = api.predict_single(
                    image, model=model, explain=explain,
                    declared_variety=None if declared == NO_DECLARED else declared,
                    lot_reference=lot, supplier=supplier, operator=operator,
                )
            st.session_state["single_result"] = {"result": result, "image": image.getvalue(), "name": image.name}
        except api.ApiError as e:
            st.error(e.message, icon=":material/error:")

# ---- Résultat ---------------------------------------------------------------
state = st.session_state.get("single_result")
if not state:
    st.info("Le résultat s'affichera ici après l'analyse.", icon=":material/info:")
    st.stop()

r = state["result"]
st.divider()

if r["verdict"]:
    title = {"CONFORME": "Le grain correspond à la variété annoncée",
             "A_VERIFIER": "Résultat à faire confirmer par un analyste",
             "NON_CONFORME": "Le grain ne correspond pas à la variété annoncée"}[r["verdict"]]
    ui.banner(r["verdict"], title, r["verdict_reason"])

c_res, c_img, c_heat = st.columns([1.3, 1, 1], gap="large")
with c_res:
    st.markdown('<div class="ogt-muted">Variété reconnue</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="ogt-hero">{r["predicted_class"]}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="ogt-muted" style="margin:.3rem 0 .8rem">Confiance : '
                f'<b style="color:#191919">{ui.pct(r["confidence"], 1)}</b></div>', unsafe_allow_html=True)
    if r["low_confidence"]:
        ui.badge("A_VERIFIER", label="Confiance faible — à vérifier")
    else:
        ui.badge("CONFORME", label="Résultat fiable")
    st.write("")
    info = r.get("variety_info") or {}
    ui.key_values([("Origine", info.get("origin", "—")),
                   ("Type de grain", info.get("grain_type", "—")),
                   ("Segment", info.get("segment", "—"))])
with c_img:
    st.image(state["image"], caption="Photo analysée", width="stretch")
with c_heat:
    if r.get("explanation"):
        st.image(base64.b64decode(r["explanation"]["image_png_base64"]),
                 caption="En rouge : les zones qui ont guidé la décision", width="stretch")

with st.expander("Voir le détail des probabilités"):
    st.plotly_chart(charts.probabilities(r["probabilities"], r["predicted_class"]), config=charts.PLOTLY_CONFIG)
    st.caption(f"Modèle : {r['model']} · traitement : {ui.num(r['processing_time_ms'], 0)} ms · "
               f"inspection n° {r['inspection_id']} enregistrée dans l'historique.")
ui.footer()
