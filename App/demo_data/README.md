# Jeu de démonstration RiceScan

Images tirées du **split de test** du notebook : le modèle ne les a jamais vues à l'entraînement.
Régénérable avec `python scripts/build_demo_data.py`.

## Onglet « Analyser un grain »
`grains_individuels/` : 2 photos par variété. Le nom du fichier donne la vraie variété
(`Basmati_1.jpg`…) : choisissez une variété annoncée identique pour obtenir « Conforme », différente
pour obtenir « Non conforme ».

## Onglet « Contrôler un lot »
Déposez le `.zip` (ou toutes les photos du dossier) et indiquez la **variété annoncée** ci-dessous.
Les fichiers sont anonymisés (`grain_001.jpg`…) ; la vérité est dans `lots/verite_terrain.csv`.

| Lot | Variété annoncée | Composition réelle (100 grains) | Verdict attendu (seuil 95 %) |
|---|---|---|---|
| `LOT-A_Basmati_conforme` | Basmati | 100 Basmati | Conforme |
| `LOT-B_Basmati_coupe` | Basmati | 80 Basmati, 12 Jasmine, 8 Ipsala | Non conforme |
| `LOT-C_Jasmine_limite` | Jasmine | 97 Jasmine, 3 Karacadag | Conforme de justesse |
| `LOT-D_Arborio_fraude` | Arborio | 40 Arborio, 60 Karacadag | Non conforme |
