import pandas as pd
import streamlit as st

from lib import api, ui

# ---- Bandeau d'accueil ------------------------------------------------------
st.markdown(
    '<div class="ogt-hero-box">'
    f'<div class="ogt-eyebrow">{ui.icon("grass")} Oryza Global Trading · Plateforme interne</div>'
    "<h1>Bienvenue sur votre plateforme</h1>"
    "<p>Cette application vous aide dans deux missions : <b>vérifier la qualité du riz importé</b> "
    "(est-ce bien la variété payée au fournisseur ?) et <b>anticiper le cours de l'action NVIDIA</b> "
    "pour le desk de trading.</p>"
    "</div>",
    unsafe_allow_html=True,
)

# ---- Les deux fonctionnalités ----------------------------------------------
ui.section("Les deux fonctionnalités principales")
c1, c2 = st.columns(2, gap="large")
with c1:
    check = ui.icon("check_circle")
    st.markdown(
        f'<div class="ogt-card"><div class="head"><div class="pic">{ui.icon("biotech")}</div>'
        '<div><div class="tag">1 · Contrôle qualité — RiceScan</div><h3>Vérifier la variété du riz</h3></div></div>'
        "<p>Certains fournisseurs mélangent des riz bon marché à des lots vendus comme premium "
        "(Basmati, Jasmine…). RiceScan reconnaît la variété de chaque grain à partir d'une simple photo.</p>"
        f"<ul><li>{check}<span><b>Un grain</b> : quelle est sa variété ?</span></li>"
        f"<li>{check}<span><b>Un lot</b> : quelle part de l'échantillon correspond à la variété annoncée, "
        "et le lot est-il conforme ?</span></li>"
        f"<li>{check}<span>5 variétés reconnues : Arborio, Basmati, Ipsala, Jasmine, Karacadag.</span></li>"
        "</ul></div>",
        unsafe_allow_html=True,
    )
    b1, b2 = st.columns(2)
    b1.page_link("views/rice_single.py", label="Analyser un grain", icon=":material/arrow_forward:")
    b2.page_link("views/rice_batch.py", label="Contrôler un lot", icon=":material/arrow_forward:")
with c2:
    st.markdown(
        f'<div class="ogt-card"><div class="head"><div class="pic">{ui.icon("candlestick_chart")}</div>'
        '<div><div class="tag">2 · Trading — Market Desk</div><h3>Prévoir le cours de NVIDIA</h3></div></div>'
        "<p>Le desk place une partie de la trésorerie sur l'action NVIDIA. L'application récupère les cours "
        "réels sur Yahoo Finance et prévoit leur évolution sur les <b>20 prochains jours de bourse</b>.</p>"
        f"<ul><li>{check}<span>Une prévision complète sur 20 séances, comparée jour après jour aux cours "
        "réels.</span></li>"
        f"<li>{check}<span>Au bout des 20 séances, une nouvelle prévision est émise "
        "<b>automatiquement</b>.</span></li>"
        f"<li>{check}<span>Une tendance simple : hausse, baisse ou stabilité attendue.</span></li></ul></div>",
        unsafe_allow_html=True,
    )
    st.page_link("views/market_forecast.py", label="Voir la prévision NVIDIA", icon=":material/arrow_forward:")

# ---- Comment utiliser ? -----------------------------------------------------
st.write("")
ui.section("Comment utiliser l'application ?", "guide pas à pas")
st.caption("Choisissez ce que vous voulez faire : chaque onglet décrit les étapes dans l'ordre.")

t_grain, t_lot, t_nvda, t_hist = st.tabs([":material/center_focus_strong: Analyser un grain",
                                          ":material/inventory_2: Contrôler un lot",
                                          ":material/candlestick_chart: Lire la prévision NVIDIA",
                                          ":material/history: Retrouver un contrôle"])

with t_grain:
    left, right = st.columns([1.4, 1], gap="large")
    with left:
        ui.steps([
            ("Ouvrez l'onglet « Analyser un grain »", "Il se trouve dans la barre de navigation en haut de l'écran."),
            ("Déposez la photo du grain", "Glissez le fichier dans la zone prévue (JPG ou PNG), ou cliquez sur "
                                          "« Browse files ». Un seul grain par photo, sur fond sombre."),
            ("Indiquez la variété annoncée (facultatif)", "Si vous choisissez la variété déclarée par le "
                                                         "fournisseur, l'application vous dira si le grain correspond."),
            ("Cliquez sur « Analyser le grain »", "Le résultat s'affiche en quelques secondes."),
            ("Lisez le résultat", "La variété reconnue s'affiche en grand, avec le niveau de confiance. "
                                  "La carte colorée montre les zones du grain qui ont guidé la décision."),
        ])
    with right:
        st.markdown("**Comment lire le niveau de confiance ?**")
        ui.legend_rows([
            ("CONFORME", "Confiance élevée (≥ 90 %) : le résultat est fiable."),
            ("A_VERIFIER", "Confiance plus faible : faites confirmer par un analyste."),
        ])
        ui.tip("Une photo nette, bien éclairée, avec le grain entier et centré donne les meilleurs résultats.")

with t_lot:
    left, right = st.columns([1.4, 1], gap="large")
    with left:
        ui.steps([
            ("Ouvrez l'onglet « Contrôler un lot »", "C'est l'usage principal à la réception d'un conteneur."),
            ("Renseignez le lot", "Référence du lot, fournisseur et surtout la variété déclarée sur la facture."),
            ("Ajoutez les photos de l'échantillon", "Sélectionnez toutes les photos de grains d'un coup, "
                                                    "ou déposez une archive .zip qui les contient."),
            ("Cliquez sur « Lancer le contrôle »", "Comptez quelques secondes pour une centaine de grains."),
            ("Lisez le verdict", "Le bandeau coloré en haut donne la décision. En dessous : la pureté du lot "
                                 "et la répartition des variétés trouvées."),
            ("Exportez si besoin", "Dans « Détail grain par grain », téléchargez le rapport pour le fournisseur."),
        ])
    with right:
        st.markdown("**Les trois verdicts possibles**")
        ui.legend_rows([
            ("CONFORME", "Le lot contient assez de grains de la variété annoncée (95 % par défaut)."),
            ("A_VERIFIER", "La pureté est bonne, mais trop de grains sont incertains : "
                           "faites une contre-analyse."),
            ("NON_CONFORME", "Trop de grains d'autres variétés : le lot ne respecte pas le contrat."),
        ])
        ui.tip("La « pureté » est la part des grains de l'échantillon qui sont bien de la variété annoncée. "
               "Exemple : 190 grains Basmati sur 200 = 95 %.")

with t_nvda:
    left, right = st.columns([1.4, 1], gap="large")
    with left:
        ui.steps([
            ("Ouvrez l'onglet « Prévision NVIDIA »", "Les cours sont récupérés sur Yahoo Finance automatiquement."),
            ("Regardez les chiffres clés en haut", "Le dernier cours de clôture, le cours prévu dans 20 séances "
                                                    "et la tendance attendue."),
            ("Lisez le graphique", "La ligne bleue montre les cours réels, la ligne orange en pointillés "
                                   "la prévision des 20 prochaines séances."),
            ("Suivez l'avancement du cycle", "La frise de 20 cases se remplit à chaque séance de bourse écoulée."),
            ("Actualisez les valeurs réelles", "Chaque jour de bourse, cliquez sur « Actualiser les valeurs réelles » "
                                               "pour récupérer le dernier cours de clôture. Un nouveau point bleu "
                                               "s'ajoute au graphique, en face de la prévision du même jour."),
            ("Comparez prévu et réalisé", "Ouvrez « Prévu vs réalisé, séance par séance » : l'écart entre la "
                                          "prévision et le cours réel s'affiche pour chaque séance déjà connue."),
        ])
    with right:
        st.markdown("**Le cycle de 20 séances**")
        ui.cycle_steps(8, 20)
        st.caption("Exemple : 8 séances écoulées sur 20.")
        st.markdown("Une prévision couvre **20 jours de bourse** (environ un mois). Quand les 20 cours réels "
                    "sont connus, elle est archivée et **une nouvelle prévision démarre automatiquement** "
                    "avec les données les plus récentes. Vous n'avez rien à faire.")
        ui.legend_rows([("HAUSSE", "le cours devrait monter de plus de 1 %"),
                        ("BAISSE", "le cours devrait baisser de plus de 1 %"),
                        ("NEUTRE", "variation attendue faible")], ui.DIRECTION)
        ui.tip("Le cours de clôture du jour est disponible après la fermeture de la Bourse de New York "
               "(vers 21h30 UTC, 20h30 UTC en été). Actualiser avant ne fait rien de mal : "
               "l'application indique simplement qu'elle est déjà à jour.")
        ui.tip("La prévision est une aide à la décision, pas un conseil d'investissement.")

with t_hist:
    ui.steps([
        ("Ouvrez l'onglet « Historique »", "Tous les contrôles et toutes les prévisions y sont conservés."),
        ("Choisissez « Contrôles qualité » ou « Prévisions NVIDIA »", "Deux sous-onglets en haut de la page."),
        ("Filtrez", "Tapez une référence de lot ou un fournisseur, ou filtrez par verdict."),
        ("Cliquez sur une ligne", "Le détail complet du contrôle s'affiche en dessous du tableau."),
    ])

# ---- Questions fréquentes ---------------------------------------------------
ui.section("Questions fréquentes")
faq = [
    ("Quel type de photo faut-il fournir ?",
     "Une photo par grain, grain entier sur fond sombre et uniforme, comme sur le banc photo du laboratoire. "
     "Formats acceptés : JPG, PNG, BMP, WEBP. Pour un lot, regroupez les photos dans un fichier .zip si elles "
     "sont nombreuses (jusqu'à 1 000 grains par contrôle)."),
    ("Combien de grains photographier pour un lot ?",
     "Au moins 100 grains pris au hasard dans plusieurs sacs. Plus l'échantillon est grand, plus le verdict "
     "est représentatif du lot."),
    ("Que faire d'un lot « À vérifier » ?",
     "Le modèle n'est pas assez sûr de lui sur trop de grains. Confiez l'échantillon à un analyste pour une "
     "vérification manuelle : les grains concernés sont listés dans « Détail grain par grain »."),
    ("Pourquoi la prévision NVIDIA ne change-t-elle pas tous les jours ?",
     "C'est voulu : une prévision couvre 20 séances. Elle est ensuite comparée aux cours réels, puis remplacée "
     "par une nouvelle. Cela permet de mesurer honnêtement la qualité des prévisions."),
    ("À quoi sert le bouton « Actualiser les valeurs réelles » ?",
     "Il va chercher sur Yahoo Finance les derniers cours de clôture de NVIDIA. Les séances nouvellement "
     "clôturées s'ajoutent au graphique et au tableau « Prévu vs réalisé ». La prévision elle-même ne change "
     "pas. Seule exception : quand la 20e séance est connue, la prévision est archivée et une nouvelle démarre. "
     "Sans clic, les cours se mettent aussi à jour tout seuls, mais seulement toutes les 15 minutes environ."),
    ("Le message « serveur ne répond pas » s'affiche",
     "Le service de calcul n'est pas démarré. Contactez l'administrateur de l'application."),
]
for question, answer in faq:
    with st.expander(question):
        st.write(answer)

# ---- Informations techniques (repliées) -------------------------------------
ui.section("Pour aller plus loin")
with st.expander("Informations techniques (modèles et serveur)"):
    try:
        cat = api.rice_models()
        st.dataframe(pd.DataFrame([{
            "Modèle": m["label"],
            "Disponible": m["available"],
            "Utilisé par défaut": m["name"] == cat["default_model"],
            "Exactitude (test)": m["test_accuracy"],
            "Erreurs sur le test": m["test_errors"],
        } for m in cat["models"]]), hide_index=True, column_config={
            "Exactitude (test)": st.column_config.NumberColumn(format="percent"),
        })
        h = api.health()
        st.caption(f"Serveur : {api.API_URL} · état : {h['status']} · calcul : {cat['device']} · "
                   f"prévision boursière : NeuralProphet (20 séances de contexte, 20 séances prévues).")
    except api.ApiError as e:
        st.warning(e.message, icon=":material/warning:")

ui.footer()
