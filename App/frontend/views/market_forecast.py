import pandas as pd
import streamlit as st

from lib import api, charts, ui

PERIODS = {"1 mois": 21, "3 mois": 63, "6 mois": 126, "1 an": 252, "Tout": 1500}

ui.page_header(
    "Prévision NVIDIA",
    "Cours prévu de l'action NVIDIA (NVDA) sur les 20 prochains jours de bourse. "
    "La prévision se renouvelle automatiquement tous les 20 jours.",
    eyebrow="Trading",
)


@st.dialog("Recalculer la prévision maintenant ?")
def confirm_refresh(history_days: int):
    st.write("La prévision en cours sera arrêtée avant la fin de ses 20 séances et remplacée par une nouvelle, "
             "calculée avec les derniers cours. **À n'utiliser qu'exceptionnellement.**")
    c1, c2 = st.columns(2)
    if c1.button("Annuler", width="stretch"):
        st.rerun()
    if c2.button("Confirmer", type="primary", width="stretch"):
        try:
            with st.spinner("Calcul de la nouvelle prévision…"):
                api.nvda_refresh(history_days)
            st.session_state["refresh_done"] = True
        except api.ApiError as e:
            st.session_state["refresh_error"] = e.message
        st.rerun()


def refresh_actuals(history_days: int, before: dict):
    """Récupère les derniers cours réels et prépare le message à afficher après le rechargement."""
    try:
        with st.spinner("Récupération des derniers cours de clôture sur Yahoo Finance…"):
            new = api.nvda_refresh_actuals(history_days)
    except api.ApiError as e:
        st.session_state["actuals_error"] = e.message
        return
    except Exception as exc:                       # garde-fou : trace complète dans les logs, message lisible à l'écran
        import traceback
        traceback.print_exc()
        st.session_state["actuals_error"] = f"Actualisation impossible ({type(exc).__name__} : {exc})."
        return
    if new["cycle"]["refreshed_now"]:
        st.session_state["actuals_msg"] = (
            "Les 20 séances sont désormais connues : la prévision a été archivée et une nouvelle a démarré.",
            ":material/autorenew:")
        return
    added = new["cycle"]["trading_days_elapsed"] - before["elapsed"]
    if added > 0:
        st.session_state["actuals_msg"] = (
            f"{added} nouvelle(s) valeur(s) réelle(s) ajoutée(s) : comparaison mise à jour.",
            ":material/check_circle:")
    elif new["market"]["last_close_date"] != before["last_close_date"]:
        st.session_state["actuals_msg"] = ("Derniers cours mis à jour.", ":material/check_circle:")
    else:
        st.session_state["actuals_msg"] = (
            f"Déjà à jour : aucune nouvelle séance clôturée depuis le "
            f"{ui.short_date(new['market']['last_close_date'])}.", ":material/info:")


def fetched_label(iso: str | None) -> str:
    if not iso:
        return "inconnue"
    return pd.Timestamp(iso).tz_convert("UTC").strftime("%d/%m/%Y à %H:%M") + " (UTC)"


if st.session_state.pop("refresh_done", False):
    st.toast("Nouvelle prévision calculée.", icon=":material/check_circle:")
if err := st.session_state.pop("refresh_error", None):
    st.error(err, icon=":material/error:")
if msg := st.session_state.pop("actuals_msg", None):
    st.toast(msg[0], icon=msg[1])
if err := st.session_state.pop("actuals_error", None):
    st.error(err, icon=":material/error:")

period = st.session_state.get("nvda_period", "3 mois")
try:
    with st.spinner("Récupération des cours sur Yahoo Finance…"):
        fc = api.nvda_forecast(PERIODS[period])
except api.ApiError as e:
    st.error(e.message, icon=":material/error:")
    st.stop()

m, cy, sig = fc["market"], fc["cycle"], fc["signal"]
if cy["refreshed_now"]:
    st.toast("Les 20 séances précédentes sont écoulées : une nouvelle prévision a été calculée.",
             icon=":material/autorenew:")

# ---- Chiffres clés ----------------------------------------------------------
k1, k2, k3 = st.columns(3)
k1.metric(f"Dernier cours ({ui.short_date(m['last_close_date'])})", ui.money(m["last_close_price"]),
          ui.pct_points(m["change_1d_pct"]) + " sur la journée")
k2.metric(f"Cours prévu le {ui.short_date(sig['target_date'])}", ui.money(sig["target_price"]),
          ui.pct_points(sig["expected_return_from_last_close_pct"]) + " par rapport à aujourd'hui")
with k3:
    with st.container(border=True):
        st.markdown('<div class="ogt-muted" style="font-size:.74rem;font-weight:600;letter-spacing:.06em;'
                    'text-transform:uppercase">Tendance sur 20 séances</div>', unsafe_allow_html=True)
        st.write("")
        ui.badge(sig["direction"], ui.DIRECTION)
        st.write("")

# ---- Avancement du cycle ----------------------------------------------------
with st.container(border=True):
    head, action = st.columns([3, 1], vertical_alignment="center")
    head.markdown(f"**Prévision en cours : séance {cy['trading_days_elapsed']} sur {cy['horizon']}**")
    if action.button("Actualiser les valeurs réelles", icon=":material/sync:", type="primary", width="stretch",
                     help="Récupère sur Yahoo Finance les derniers cours de clôture et les compare à la prévision. "
                          "La prévision elle-même n'est pas modifiée."):
        refresh_actuals(PERIODS[period], {"elapsed": cy["trading_days_elapsed"],
                                          "last_close_date": m["last_close_date"]})
        st.rerun()
    ui.cycle_steps(cy["trading_days_elapsed"], cy["horizon"])
    st.caption(f"Calculée à partir du cours du {ui.short_date(cy['origin_date'])} ({ui.money(cy['origin_price'])}). "
               f"Nouvelle prévision automatique après le {ui.short_date(cy['expected_refresh_after'])}. "
               f"Cours réels récupérés le {fetched_label(m.get('fetched_at'))}.")

# ---- Graphique --------------------------------------------------------------
choice = st.segmented_control("Période affichée", list(PERIODS), default=period, key="nvda_period_ctrl")
if choice and choice != period:
    st.session_state["nvda_period"] = choice
    st.rerun()
st.plotly_chart(charts.forecast(fc["history"], fc["forecast"], cy), config=charts.PLOTLY_CONFIG)
st.caption(f"Bleu : cours réels — avec points sur la période prévue ({cy['trading_days_elapsed']} séance(s) "
           f"déjà connue(s) sur {cy['horizon']}) · Orange pointillé : les {cy['horizon']} prévisions. "
           "L'écart entre les deux courbes montre la précision du modèle.")

# ---- Détails (repliés) ------------------------------------------------------
perf = fc["realized_performance"]
with st.expander("Prévu vs réalisé, séance par séance"):
    if perf:
        p1, p2 = st.columns(2)
        p1.metric("Écart moyen", ui.money(perf["mae"]), help="Différence moyenne entre prévu et réel, en dollars.")
        p2.metric("Écart moyen en %", ui.pct_points(perf["mape_pct"], signed=False))
    else:
        st.caption("Aucune séance réalisée depuis le calcul de la prévision : la comparaison apparaîtra après "
                   "la prochaine clôture. Cliquez alors sur « Actualiser les valeurs réelles ».")
    st.dataframe(pd.DataFrame([{
        "Séance": f"J+{r['step']}",
        "Date": ui.short_date(r["date"]),
        "Prévu ($)": r["predicted_price"],
        "Réel ($)": r["actual_price"],
        "Écart (%)": r["error_pct"],
    } for r in fc["forecast"]]), hide_index=True, height=300, column_config={
        "Prévu ($)": st.column_config.NumberColumn(format="%.2f"),
        "Réel ($)": st.column_config.NumberColumn(format="%.2f"),
        "Écart (%)": st.column_config.NumberColumn(format="%+.2f"),
    })

with st.expander("Options et informations sur le modèle"):
    model = fc["model"]
    ui.key_values([
        ("Modèle", f"{model['name']} ({model['lookback']} séances de contexte)"),
        ("Source des cours", m["data_source"]),
        ("Précision au test", f"rRMSE {ui.num(model['test_rRMSE'], 3)} (sous 1 = meilleur qu'une prévision naïve)"),
    ])
    st.write("")
    if st.button("Recalculer la prévision maintenant", icon=":material/refresh:"):
        confirm_refresh(PERIODS[period])

st.caption(f":material/info: {sig['disclaimer']}")
ui.footer()
