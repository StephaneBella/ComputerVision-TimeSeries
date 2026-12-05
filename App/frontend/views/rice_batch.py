import json

import pandas as pd
import streamlit as st

from lib import api, charts, ui

NO_DECLARED = "Je ne sais pas / pas de contrôle"
IMAGE_TYPES = ["jpg", "jpeg", "png", "bmp", "webp"]

ui.page_header(
    "Contrôler un lot",
    "Vérifiez qu'un lot importé contient bien la variété annoncée, à partir des photos d'un échantillon de grains.",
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
with st.form("batch_form", border=False):
    st.markdown("**① Le lot**")
    a, b, c = st.columns(3)
    declared = a.selectbox("Variété annoncée sur la facture", [NO_DECLARED] + catalog["classes"])
    lot = b.text_input("Référence du lot", placeholder="ex. LOT-2026-0412")
    supplier = c.text_input("Fournisseur", placeholder="ex. Siam Rice Export")

    st.markdown("**② Les photos de l'échantillon**")
    uploads = st.file_uploader("Photos des grains ou archive .zip", type=IMAGE_TYPES + ["zip"],
                               accept_multiple_files=True,
                               help="Sélectionnez toutes les photos d'un coup, ou une archive .zip qui les contient.")

    with st.expander("Options avancées"):
        o1, o2, o3 = st.columns(3)
        threshold = o1.slider("Pureté minimale exigée", 0.80, 1.00,
                              float(catalog.get("default_purity_threshold", 0.95)), 0.01, format="%.2f")
        model = o2.selectbox("Modèle d'analyse", names, index=default_idx, format_func=lambda n: models[n]["label"])
        operator = o3.text_input("Analyste")

    submitted = st.form_submit_button("Lancer le contrôle", type="primary", icon=":material/play_arrow:",
                                      width="stretch")

if submitted:
    images = [f for f in uploads or [] if not f.name.lower().endswith(".zip")]
    archives = [f for f in uploads or [] if f.name.lower().endswith(".zip")]
    if not images and not archives:
        st.warning("Ajoutez les photos des grains (ou une archive .zip).", icon=":material/warning:")
    elif len(archives) > 1:
        st.warning("Une seule archive .zip à la fois, s'il vous plaît.", icon=":material/warning:")
    else:
        try:
            with st.spinner("Analyse de l'échantillon en cours…", show_time=True):
                st.session_state["batch_result"] = api.predict_batch(
                    images, archives[0] if archives else None, model=model, purity_threshold=threshold,
                    declared_variety=None if declared == NO_DECLARED else declared,
                    lot_reference=lot, supplier=supplier, operator=operator,
                )
        except api.ApiError as e:
            st.error(e.message, icon=":material/error:")

r = st.session_state.get("batch_result")
if not r:
    st.info("Le verdict s'affichera ici après le contrôle.", icon=":material/info:")
    st.stop()

# ---- Verdict ----------------------------------------------------------------
st.divider()
ref = f"Lot {r['lot_reference']}" if r["lot_reference"] else "Lot"
if r["verdict"]:
    titles = {"CONFORME": f"{ref} conforme", "A_VERIFIER": f"{ref} à vérifier", "NON_CONFORME": f"{ref} non conforme"}
    ui.banner(r["verdict"], titles[r["verdict"]], r["verdict_reason"])
else:
    ui.banner("NEUTRE", f"{ref} — variété principale : {r['dominant_variety']}",
              "Aucune variété annoncée : identification seule, sans verdict de conformité.")

k1, k2, k3, k4 = st.columns(4)
k1.metric("Grains analysés", ui.integer(r["n_grains_analyzed"]))
if r["purity"] is not None:
    k2.metric(f"Pureté en {r['declared_variety']}", ui.pct(r["purity"], 1),
              f"seuil exigé : {ui.pct(r['purity_threshold'], 0)}", delta_color="off")
else:
    k2.metric("Part de la variété principale", ui.pct(r["distribution"][r["dominant_variety"]]["share"], 1))
k3.metric("Variété principale", r["dominant_variety"])
k4.metric("Grains à vérifier", ui.integer(r["low_confidence_count"]),
          "confiance faible" if r["low_confidence_count"] else None, delta_color="off")

if r["purity"] is not None:
    ui.purity_gauge(r["purity"], r["purity_threshold"], r["verdict"])

ui.section("Variétés trouvées dans l'échantillon")
st.plotly_chart(charts.distribution(r["distribution"], r["declared_variety"]), config=charts.PLOTLY_CONFIG)

# ---- Détail (replié) --------------------------------------------------------
classes = list(r["distribution"])
grains = pd.DataFrame([{
    "Fichier": g["filename"],
    "Variété reconnue": g["predicted_class"],
    "Confiance": g["confidence"],
    "Statut": "À vérifier" if g["low_confidence"] else (
        "Autre variété" if r["declared_variety"] and g["predicted_class"] != r["declared_variety"] else "OK"),
} for g in r["grains"]])

with st.expander(f"Détail grain par grain et export ({len(grains)} grains)"):
    only = st.segmented_control("Afficher", ["Tous", "À vérifier", "Autre variété"], default="Tous")
    shown = grains if only in (None, "Tous") else grains[grains["Statut"] == only]
    st.dataframe(shown, hide_index=True, height=360, column_config={
        "Confiance": st.column_config.ProgressColumn("Confiance", min_value=0, max_value=1, format="percent"),
    })
    if r["rejected"]:
        st.warning(f"{len(r['rejected'])} fichier(s) illisible(s) ignoré(s) : "
                   + ", ".join(x["filename"] for x in r["rejected"][:5])
                   + ("…" if len(r["rejected"]) > 5 else ""), icon=":material/warning:")
    slug = (r["lot_reference"] or r["inspection_id"][:8]).replace(" ", "_")
    e1, e2 = st.columns(2)
    detail = pd.DataFrame([{**{"Fichier": g["filename"], "Variété reconnue": g["predicted_class"],
                               "Confiance": g["confidence"], "Incertain": g["low_confidence"]},
                            **{f"P({c})": g["probabilities"].get(c) for c in classes}} for g in r["grains"]])
    e1.download_button("Télécharger le détail (Excel / CSV)",
                       detail.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                       file_name=f"controle_{slug}.csv", mime="text/csv", icon=":material/download:",
                       width="stretch")
    report = {k: v for k, v in r.items() if k not in ("grains", "low_confidence_grains")}
    e2.download_button("Télécharger le rapport (JSON)", json.dumps(report, ensure_ascii=False, indent=2),
                       file_name=f"controle_{slug}.json", mime="application/json",
                       icon=":material/description:", width="stretch")
    st.plotly_chart(charts.confidence_histogram([g["confidence"] for g in r["grains"]],
                                                r["low_confidence_threshold"]), config=charts.PLOTLY_CONFIG)
    st.caption(f"Inspection n° {r['inspection_id']} · modèle {r['model']} · "
               f"{ui.num(r['processing_time_ms'] / 1000, 1)} s de traitement.")
ui.footer()
