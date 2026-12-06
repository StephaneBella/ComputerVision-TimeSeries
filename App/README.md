# Oryza Global Trading — Plateforme interne

> Contexte **fictif** servant de cadre applicatif aux deux projets de deep learning de ce dépôt.

## 1. L'entreprise

**Oryza Global Trading (OGT)** est un négociant importateur de riz basé à Abidjan. L'entreprise achète
des riz premium et de spécialité auprès de fournisseurs en Italie, en Inde/Pakistan, en Thaïlande et en
Turquie, puis les revend à la grande distribution et à la restauration en Afrique de l'Ouest.
Elle importe cinq variétés : **Arborio, Basmati, Ipsala, Jasmine et Karacadag**.

### Le problème : la fraude par coupage

Un conteneur déclaré « Basmati » ou « Jasmine » se vend 2 à 3 fois plus cher qu'un riz standard.
Certains fournisseurs **coupent leurs lots** avec des variétés moins chères. Aujourd'hui, la conformité
est vérifiée à la réception par un analyste qui trie à l'œil un échantillon de grains. Ce contrôle :

- est **lent** : environ 45 minutes par échantillon, ce qui crée un goulot d'étranglement au port ;
- est **subjectif** : les résultats varient d'un analyste à l'autre et sont difficiles à défendre face à un fournisseur ;
- n'est **pas tracé** : il ne laisse aucun historique exploitable en cas de litige ou pour noter les fournisseurs.

### La solution : RiceScan

Au laboratoire de réception, chaque grain de l'échantillon est photographié sur fond noir.
**RiceScan** identifie la variété de chaque grain avec un réseau de neurones (CNN + attention CBAM,
99,95 % d'exactitude sur le jeu de test). Pour un lot, il calcule :

- la **répartition des variétés** dans l'échantillon ;
- la **pureté**, c'est-à-dire la part des grains de la variété déclarée ;
- un **verdict** : `CONFORME`, `A_VERIFIER` (trop de grains incertains) ou `NON_CONFORME` (pureté sous le seuil contractuel, 95 % par défaut) ;
- une **carte d'explicabilité** (Grad-CAM ou attention rollout) qui montre ce que le modèle a regardé, utile pour argumenter face à un fournisseur.

Chaque inspection est historisée, ce qui donne la traçabilité, les statistiques de non-conformité et le suivi des fournisseurs.

### Activité annexe : le Market Desk

OGT place une partie de sa trésorerie sur les marchés actions. Le desk suit en particulier
**NVIDIA (NVDA)**. Le module **Market Desk** se connecte à Yahoo Finance et fonctionne en cycles :

1. Il émet une **prévision des 20 prochaines séances** avec NeuralProphet (lookback de 20 jours, sélectionné dans le notebook).
2. Tant que le cycle est en cours, l'API confronte chaque jour la prévision aux cours réels : erreur par jour, MAE, MAPE, rRMSE.
3. Quand **les 20 séances réelles sont connues**, le cycle est clôturé et sa performance archivée. Le contexte est rafraîchi depuis Yahoo et une **nouvelle prévision de 20 jours** est émise.

---

## 2. Architecture

```
App/
├── backend/                    Django REST Framework (backend commun)
│   ├── config/                 settings, urls
│   └── apps/
│       ├── core/               health check, exceptions communes
│       ├── rice/               RiceScan  : inférence, verdicts, historique
│       └── trading/            Market Desk : Yahoo Finance, NeuralProphet, cycles
└── frontend/                   Streamlit (client du backend uniquement, aucun modèle chargé)
    ├── .streamlit/config.toml  thème et réglages Streamlit personnalisés
    ├── app.py                  point d'entrée + navigation
    ├── lib/                    client API, composants UI, graphiques Plotly
    └── views/                  pages de l'application
```

### Onglets du frontend (navigation en haut de page)

| Onglet | Usage |
|---|---|
| Accueil | Présentation des deux fonctionnalités + guide « Comment utiliser ? » pas à pas + FAQ |
| Analyser un grain | Photo → variété reconnue, confiance, carte d'attention, verdict vs variété annoncée |
| Contrôler un lot | Photos / ZIP → verdict, pureté, variétés trouvées, détail et export |
| Prévision NVIDIA | Cours réels + prévision 20 séances, tendance, avancement du cycle, prévu vs réalisé |
| Historique | Sous-onglets « Contrôles qualité » (registre filtrable) et « Prévisions NVIDIA » (cycles passés) |

Les réglages techniques (modèle, seuil de pureté, recalcul forcé de la prévision) sont regroupés dans des
sections « Options avancées » repliées par défaut.

Le backend lit directement les modèles entraînés dans les notebooks, sans copie :

| Module | Artefacts utilisés |
|---|---|
| RiceScan | `Applied_Computer_vision/Models/{DeepCNN,DeepCNN_CBAM,ViT_scratch}.pt`, `normalization.json`, `results.json` |
| Market Desk | `Deep_Learning_for_Time_Series/Notebooks/models/neuralprophet_nvda.np`, `meta.json` |

Ces chemins peuvent être modifiés dans `.env` (`RICE_MODELS_DIR`, `TRADING_MODELS_DIR`).

---

## 3. Installation et lancement

```powershell
cd App/backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env            # optionnel

python manage.py makemigrations rice trading
python manage.py migrate
python manage.py createsuperuser  # optionnel : accès à /admin
python manage.py runserver        # port 8080 par défaut
```

- Documentation interactive (Swagger, avec formulaires d'upload) : http://127.0.0.1:8080/api/docs/
- Admin Django : http://127.0.0.1:8080/admin/

Les modèles sont chargés à la première requête qui en a besoin. La première prédiction est donc plus lente.

### Frontend (dans un second terminal)

```powershell
cd App/frontend
pip install -r requirements.txt
$env:OGT_API_URL = "http://127.0.0.1:8080"   # optionnel : 8080 est déjà la valeur par défaut
streamlit run app.py
```

L'application est ensuite accessible sur http://localhost:8501.

---

## 4. Endpoints

### Système
| Méthode | URL | Rôle |
|---|---|---|
| GET | `/api/health/` | État de la base et présence des fichiers de modèles |

### RiceScan
| Méthode | URL | Rôle |
|---|---|---|
| POST | `/api/rice/predict/` | **Prédiction individuelle** (un grain) |
| POST | `/api/rice/predict/batch/` | **Prédiction en batch** (lot : fichiers multiples et/ou `.zip`) |
| GET | `/api/rice/models/` | Modèles disponibles et métriques de test |
| GET | `/api/rice/varieties/` | Référentiel des variétés |
| GET | `/api/rice/inspections/` | Historique, avec les filtres `kind`, `verdict`, `variety`, `search` et `page` |
| GET | `/api/rice/inspections/<uuid>/` | Détail d'une inspection, grain par grain |
| GET | `/api/rice/stats/` | Indicateurs qualité agrégés |

**`/predict/`** (multipart) : `image` (obligatoire), `model`, `explain` (true/false), `declared_variety`,
`lot_reference`, `supplier`, `operator`.

**`/predict/batch/`** (multipart) : `images` (champ répété) et/ou `archive` (.zip), `declared_variety`,
`purity_threshold` (0.5–1, 0.95 par défaut), `model`, `lot_reference`, `supplier`, `operator`.

### Market Desk
| Méthode | URL | Rôle |
|---|---|---|
| GET | `/api/trading/nvda/forecast/?history_days=120` | **Prévision NVIDIA** du cycle courant (renouvelée automatiquement à échéance) |
| POST | `/api/trading/nvda/actuals/refresh/` | Actualiser les cours réels depuis Yahoo (sans cache) : met à jour la comparaison prévu / réalisé, sans recalculer la prévision |
| POST | `/api/trading/nvda/forecast/refresh/` | Forcer une nouvelle prévision |
| GET | `/api/trading/nvda/cycles/?status=CLOSED` | Historique des cycles et de leur performance réalisée |

**Premier cycle** : il part du **27/11/2026**, dernier jour réel utilisé dans le notebook
(`reload_actuals`). Les 20 prévisions couvrent donc les séances à partir du 30/11, et les cours réels déjà
publiés sont affichés en face. Ensuite les cycles s'enchaînent normalement tous les 20 jours. La date est
réglable via `TRADING_INITIAL_ORIGIN` dans `.env`. Si un cycle existe déjà en base, repartez de cette date avec :
```powershell
python manage.py refresh_forecast --origin 2026-11-27
```

Pour un renouvellement automatique sans attendre une consultation de l'API, planifiez chaque soir de
bourse la commande suivante (Planificateur de tâches Windows ou cron) :
```powershell
python manage.py refresh_forecast          # renouvelle seulement si les 20 séances sont écoulées
python manage.py refresh_forecast --force  # renouvelle immédiatement
```

---

## 5. Jeu de démonstration

`App/demo_data/` contient des images du split de test, prêtes pour la démo : 10 grains individuels
et 4 lots de 100 grains (conforme, coupé, limite, fraude), en dossier et en `.zip`. Le détail et les
verdicts attendus sont dans [demo_data/README.md](demo_data/README.md).

## 6. Exemples de test (PowerShell, `curl.exe`)

```powershell
# À lancer depuis App/backend
$IMG = "..\demo_data\grains_individuels\Basmati_1.jpg"

# Santé
curl.exe http://127.0.0.1:8080/api/health/

# Un grain, avec carte Grad-CAM et contrôle contre la variété déclarée
curl.exe -X POST http://127.0.0.1:8080/api/rice/predict/ `
  -F "image=@$IMG" -F "explain=true" -F "declared_variety=Basmati"

# Un lot : plusieurs fichiers
curl.exe -X POST http://127.0.0.1:8080/api/rice/predict/batch/ `
  -F "images=@..\demo_data\grains_individuels\Basmati_1.jpg" -F "images=@..\demo_data\grains_individuels\Basmati_2.jpg" `
  -F "declared_variety=Basmati" -F "lot_reference=LOT-2026-001"

# Un lot : archive ZIP
curl.exe -X POST http://127.0.0.1:8080/api/rice/predict/batch/ `
  -F "archive=@..\demo_data\lots\LOT-B_Basmati_coupe.zip" -F "declared_variety=Basmati" -F "lot_reference=LOT-B"

# Prévision NVIDIA
curl.exe "http://127.0.0.1:8080/api/trading/nvda/forecast/?history_days=60"
```

---

## 7. Notes

- **Sécurité** : l'API est ouverte (`AllowAny`) pour la phase de test. Il faudra ajouter une authentification avant tout déploiement.
- **Prétraitement** : il reproduit exactement l'`eval_tf` du notebook (redimensionnement bilinéaire en 128×128 puis normalisation `MEAN`/`STD`). Il est codé avec PIL et numpy, sans torchvision.
- **NeuralProphet** : le fichier `.np` est chargé avec `weights_only=False`, comme dans le notebook. C'est acceptable parce que l'artefact est produit en interne. Le modèle n'est **pas ré-entraîné** au renouvellement d'un cycle : seul le contexte (les 20 derniers cours) est rafraîchi.
- **Séance en cours** : tant que la clôture américaine (16h30, heure de New York) n'est pas passée, la barre du jour renvoyée par Yahoo est ignorée, pour ne pas compter une séance incomplète.
