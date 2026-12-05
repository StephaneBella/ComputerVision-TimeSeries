import pandas as pd
import streamlit as st

from lib import api, charts, ui

ui.page_header(
    "Historique",
    "Retrouvez tous les contrôles qualité effectués et toutes les prévisions NVIDIA passées.",
    eyebrow="Archives",
)

VERDICTS = {"Tous les verdicts": None, "Conforme": "CONFORME", "À vérifier": "A_VERIFIER",
            "Non conforme": "NON_CONFORME"}
VERDICT_TEXT = {"CONFORME": "Conforme", "A_VERIFIER": "À vérifier", "NON_CONFORME": "Non conforme"}


# ---------------------------------------------------------------------- #
# Contrôles qualité
# ---------------------------------------------------------------------- #
def quality_tab():
    f1, f2 = st.columns([2, 1])
    search = f1.text_input("Rechercher", placeholder="Référence de lot, fournisseur ou analyste…",
                           label_visibility="collapsed")
    verdict = f2.selectbox("Verdict", list(VERDICTS), label_visibility="collapsed")

    filters = dict(search=search, verdict=VERDICTS[verdict])
    if st.session_state.get("history_filters") != filters:
        st.session_state["history_filters"], st.session_state["history_page"] = filters, 1
    page_no = st.session_state.get("history_page", 1)

    try:
        data = api.inspections(**filters, page=page_no)
    except api.ApiError as e:
        st.error(e.message, icon=":material/error:")
        return

    rows = data["results"]
    if not rows:
        st.info("Aucun contrôle ne correspond à votre recherche.", icon=":material/info:")
        return

    df = pd.DataFrame([{
        "id": r["id"],
        "Date": ui.day(r["created_at"]),
        "Type": "Lot" if r["kind"] == "batch" else "Grain",
        "Lot": r["lot_reference"] or "—",
        "Fournisseur": r["supplier"] or "—",
        "Variété annoncée": r["declared_variety"] or "—",
        "Variété trouvée": r["dominant_variety"],
        "Pureté": r["purity"],
        "Verdict": VERDICT_TEXT.get(r["verdict"], "—"),
    } for r in rows])

    st.caption(f"{data['count']} contrôle(s). Cliquez sur une ligne pour voir le détail.")
    event = st.dataframe(df.drop(columns="id"), hide_index=True, on_select="rerun", selection_mode="single-row",
                         key="history_table", column_config={
                             "Pureté": st.column_config.ProgressColumn("Pureté", min_value=0, max_value=1,
                                                                       format="percent")})

    n_pages = max(1, -(-data["count"] // 20))
    if n_pages > 1:
        p1, p2, p3 = st.columns([1, 2, 1])
        if p1.button("Précédent", icon=":material/chevron_left:", disabled=data["previous"] is None,
                     width="stretch"):
            st.session_state["history_page"] = page_no - 1
            st.rerun()
        p2.markdown(f"<div style='text-align:center' class='ogt-muted'>Page {page_no} / {n_pages}</div>",
                    unsafe_allow_html=True)
        if p3.button("Suivant", icon=":material/chevron_right:", disabled=data["next"] is None,
                     width="stretch"):
            st.session_state["history_page"] = page_no + 1
            st.rerun()

    selected = event.selection.rows if event and event.selection else []
    if not selected or selected[0] >= len(df):
        return

    try:
        d = api.inspection(df.iloc[selected[0]]["id"])
    except api.ApiError as e:
        st.error(e.message, icon=":material/error:")
        return
    st.divider()
    ui.section(f"Détail — {d['lot_reference'] or 'contrôle'} du {ui.day(d['created_at'])}")
    if d["verdict"]:
        ui.banner(d["verdict"], d["verdict_label"], d["verdict_reason"])
    left, right = st.columns([1, 1.3], gap="large")
    with left:
        ui.key_values([
            ("Type", d["kind_label"]),
            ("Fournisseur", d["supplier"] or "—"),
            ("Analyste", d["operator"] or "—"),
            ("Variété annoncée", d["declared_variety"] or "—"),
            ("Variété trouvée", d["dominant_variety"]),
            ("Pureté", ui.pct(d["purity"], 1) if d["purity"] is not None else "—"),
            ("Grains analysés", ui.integer(d["n_grains"])),
            ("Grains à vérifier", ui.integer(d["low_confidence_count"])),
        ])
    with right:
        st.plotly_chart(charts.distribution(d["distribution"], d["declared_variety"] or None),
                        config=charts.PLOTLY_CONFIG)


# ---------------------------------------------------------------------- #
# Prévisions NVIDIA
# ---------------------------------------------------------------------- #
def forecasts_tab():
    try:
        data = api.nvda_cycles(page=1)
    except api.ApiError as e:
        st.error(e.message, icon=":material/error:")
        return

    cycles = data["results"]
    if not cycles:
        st.info("Aucune prévision pour l'instant. Ouvrez l'onglet « Prévision NVIDIA » pour lancer la première.",
                icon=":material/info:")
        return

    closed = [c for c in cycles if c["status"] == "CLOSED" and c["realized_rrmse"] is not None]
    k1, k2, k3 = st.columns(3)
    k1.metric("Prévisions émises", ui.integer(data["count"]))
    k2.metric("Prévisions terminées", ui.integer(len(closed)))
    hits = [c["direction_correct"] for c in closed if c["direction_correct"] is not None]
    k3.metric("Tendance correctement prévue", ui.pct(sum(hits) / len(hits), 0) if hits else "—",
              help="Part des prévisions terminées dont la tendance (hausse/baisse) s'est vérifiée.")

    if closed:
        ui.section("Qualité des prévisions terminées", "barre sous la ligne pointillée = meilleure qu'une prévision naïve")
        st.plotly_chart(charts.cycles_rrmse(cycles), config=charts.PLOTLY_CONFIG)

    st.dataframe(pd.DataFrame([{
        "Calculée à partir du": ui.short_date(c["origin_date"]),
        "Cours de départ ($)": c["origin_price"],
        "Cours prévu à 20 séances ($)": c["predictions"][-1]["price"] if c["predictions"] else None,
        "Statut": "En cours" if c["status"] == "ACTIVE" else "Terminée",
        "Écart moyen (%)": c["realized_mape"],
        "Tendance": {True: "Correcte", False: "Inversée"}.get(c["direction_correct"], "—"),
    } for c in cycles]), hide_index=True, column_config={
        "Cours de départ ($)": st.column_config.NumberColumn(format="%.2f"),
        "Cours prévu à 20 séances ($)": st.column_config.NumberColumn(format="%.2f"),
        "Écart moyen (%)": st.column_config.NumberColumn(format="%.2f"),
    })


tab_quality, tab_forecasts = st.tabs([":material/inventory_2: Contrôles qualité",
                                      ":material/candlestick_chart: Prévisions NVIDIA"])
with tab_quality:
    quality_tab()
with tab_forecasts:
    forecasts_tab()
ui.footer()
