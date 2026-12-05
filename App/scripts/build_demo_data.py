"""
Construit le jeu de démonstration RiceScan dans App/demo_data/ à partir du split de TEST du notebook
(images jamais vues pendant l'entraînement).

    python scripts/build_demo_data.py [--dataset CHEMIN_Rice_Image_Dataset]

Contenu généré :
  grains_individuels/   2 photos par variété (nom = vraie variété)   -> « Analyser un grain »
  lots/<LOT>/           échantillons anonymisés (grain_001.jpg …)    -> « Contrôler un lot »
  lots/<LOT>.zip        même échantillon en archive
  lots/verite_terrain.csv  vraie variété de chaque grain des lots
"""
from __future__ import annotations

import argparse
import csv
import random
import shutil
import zipfile
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
PROJECT = APP_DIR.parent
SPLIT_TEST = PROJECT / "Applied_Computer_vision" / "Notebooks" / "outputs" / "split_test.csv"
DEFAULT_DATASET = (Path.home() / ".cache" / "kagglehub" / "datasets" / "muratkokludataset"
                   / "rice-image-dataset" / "versions" / "1" / "Rice_Image_Dataset")
OUT = APP_DIR / "demo_data"
SEED = 2026
CLASSES = ["Arborio", "Basmati", "Ipsala", "Jasmine", "Karacadag"]

# Lots de démonstration : (référence, variété déclarée, composition réelle, scénario attendu)
LOTS = [
    ("LOT-A_Basmati_conforme", "Basmati", {"Basmati": 100}, "CONFORME (pureté 100 %)"),
    ("LOT-B_Basmati_coupe", "Basmati", {"Basmati": 80, "Jasmine": 12, "Ipsala": 8},
     "NON_CONFORME (pureté ~80 % < 95 %)"),
    ("LOT-C_Jasmine_limite", "Jasmine", {"Jasmine": 97, "Karacadag": 3}, "CONFORME de justesse (pureté ~97 %)"),
    ("LOT-D_Arborio_fraude", "Arborio", {"Arborio": 40, "Karacadag": 60}, "NON_CONFORME (fraude massive)"),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    args = parser.parse_args()
    if not (args.dataset / "Basmati").is_dir():
        raise SystemExit(f"Dataset introuvable : {args.dataset}")

    with SPLIT_TEST.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    pool = {c: [args.dataset / Path(r["rel"].replace("\\", "/")) for r in rows if r["class"] == c] for c in CLASSES}
    rng = random.Random(SEED)
    for c in CLASSES:
        rng.shuffle(pool[c])

    def take(cls: str, n: int) -> list[Path]:
        picked, pool[cls] = pool[cls][:n], pool[cls][n:]     # pas de doublon entre dossiers
        return picked

    if OUT.exists():
        shutil.rmtree(OUT)

    # 1. Grains individuels
    single = OUT / "grains_individuels"
    single.mkdir(parents=True)
    for c in CLASSES:
        for i, src in enumerate(take(c, 2), start=1):
            shutil.copy2(src, single / f"{c}_{i}{src.suffix.lower()}")

    # 2. Lots
    lots_dir = OUT / "lots"
    lots_dir.mkdir()
    truth = []
    for ref, declared, composition, expected in LOTS:
        grains = [(c, p) for c, n in composition.items() for p in take(c, n)]
        rng.shuffle(grains)
        lot_dir = lots_dir / ref
        lot_dir.mkdir()
        with zipfile.ZipFile(lots_dir / f"{ref}.zip", "w", zipfile.ZIP_DEFLATED) as zf:
            for i, (cls, src) in enumerate(grains, start=1):
                name = f"grain_{i:03d}{src.suffix.lower()}"
                shutil.copy2(src, lot_dir / name)
                zf.write(src, arcname=name)
                truth.append({"lot": ref, "fichier": name, "variete_reelle": cls, "variete_declaree": declared,
                              "resultat_attendu": expected})
        print(f"{ref:26s} {len(grains):3d} grains  déclaré={declared:9s} -> {expected}")

    with (lots_dir / "verite_terrain.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(truth[0]), delimiter=";")
        writer.writeheader()
        writer.writerows(truth)
    print(f"\nJeu de démonstration créé dans {OUT}")


if __name__ == "__main__":
    main()
