"""
Logique métier RiceScan : lecture des images, inférence par paquets, verdict de conformité, persistance.

Règle de conformité d'un lot (variété déclarée fournie) :
  * pureté = part des grains classés dans la variété déclarée
  * pureté < seuil                                   -> NON_CONFORME
  * pureté >= seuil mais trop de grains incertains   -> A_VERIFIER
  * sinon                                            -> CONFORME
"""
from __future__ import annotations

import io
import time
import zipfile
from collections import Counter
from pathlib import PurePosixPath

from django.conf import settings
from django.db import transaction
from PIL import Image
from rest_framework.exceptions import ValidationError

from .catalog import VARIETIES
from .inference import get_classifier
from .models import GrainPrediction, Inspection

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}


# ---------------------------------------------------------------------- #
# Lecture des images
# ---------------------------------------------------------------------- #
def _open_image(fileobj) -> Image.Image:
    if hasattr(fileobj, "seek"):
        fileobj.seek(0)
    img = Image.open(fileobj)
    img.load()
    return img.convert("RGB")


def _iter_uploaded(files):
    for f in files:
        try:
            yield f.name, _open_image(f), None
        except Exception as exc:  # image corrompue ou format non supporté
            yield f.name, None, f"Image illisible ({exc.__class__.__name__})."


def _archive_entries(archive) -> tuple[zipfile.ZipFile, list[zipfile.ZipInfo]]:
    try:
        zf = zipfile.ZipFile(archive)
    except zipfile.BadZipFile:
        raise ValidationError({"archive": "L'archive n'est pas un fichier ZIP valide."})
    entries = []
    for info in zf.infolist():
        path = PurePosixPath(info.filename)
        if info.is_dir() or path.parts[:1] == ("__MACOSX",) or path.name.startswith("."):
            continue
        if path.suffix.lower() in IMAGE_EXTENSIONS:
            entries.append(info)
    max_bytes = settings.RICE["MAX_ARCHIVE_UNCOMPRESSED_MB"] * 1024 * 1024
    if sum(i.file_size for i in entries) > max_bytes:
        raise ValidationError({"archive": f"Archive trop volumineuse une fois décompressée "
                                          f"(max {settings.RICE['MAX_ARCHIVE_UNCOMPRESSED_MB']} Mo)."})
    return zf, entries


def _iter_archive(zf: zipfile.ZipFile, entries: list[zipfile.ZipInfo]):
    for info in entries:
        try:
            with zf.open(info) as fh:
                yield info.filename, _open_image(io.BytesIO(fh.read())), None
        except Exception as exc:
            yield info.filename, None, f"Image illisible ({exc.__class__.__name__})."


# ---------------------------------------------------------------------- #
# Synthèse / verdict
# ---------------------------------------------------------------------- #
def _pct(x: float) -> str:
    return f"{x * 100:.1f} %"


def build_summary(grains: list[dict], classes: list[str], declared: str | None, threshold: float) -> dict:
    n = len(grains)
    counts = Counter(g["predicted_class"] for g in grains)
    low = sum(g["low_confidence"] for g in grains)
    summary = {
        "distribution": {c: {"count": counts.get(c, 0), "share": round(counts.get(c, 0) / n, 4) if n else 0.0}
                         for c in classes},
        "dominant_variety": counts.most_common(1)[0][0] if n else "",
        "mean_confidence": round(sum(g["confidence"] for g in grains) / n, 6) if n else None,
        "low_confidence_count": low,
        "low_confidence_ratio": round(low / n, 4) if n else 0.0,
        "purity": None,
        "purity_threshold": None,
        "verdict": "",
        "verdict_reason": "Aucune variété déclarée : identification seule, pas de contrôle de conformité.",
    }
    if not declared or not n:
        return summary

    purity = counts.get(declared, 0) / n
    review_ratio = settings.RICE["REVIEW_RATIO_THRESHOLD"]
    contaminants = [(c, k) for c, k in counts.most_common() if c != declared]
    summary.update(purity=round(purity, 4), purity_threshold=threshold)

    if purity < threshold:
        detail = ", ".join(f"{c} ({k})" for c, k in contaminants[:3])
        summary["verdict"] = Inspection.Verdict.NON_CONFORME
        summary["verdict_reason"] = (f"Pureté {_pct(purity)} inférieure au seuil de {_pct(threshold)} "
                                     f"pour {declared}. Variétés étrangères détectées : {detail}.")
    elif n and low / n > review_ratio:
        summary["verdict"] = Inspection.Verdict.A_VERIFIER
        summary["verdict_reason"] = (f"Pureté {_pct(purity)} conforme, mais {low} grain(s) classé(s) avec une "
                                     f"confiance insuffisante ({_pct(low / n)} > {_pct(review_ratio)}). "
                                     f"Contre-analyse manuelle recommandée.")
    else:
        summary["verdict"] = Inspection.Verdict.CONFORME
        summary["verdict_reason"] = f"Pureté {_pct(purity)} ≥ seuil de {_pct(threshold)} pour {declared}."
    return summary


# ---------------------------------------------------------------------- #
# Cas d'usage
# ---------------------------------------------------------------------- #
def _persist(kind, meta, summary, grains, n_received, n_rejected, elapsed_ms) -> Inspection:
    with transaction.atomic():
        inspection = Inspection.objects.create(
            kind=kind,
            lot_reference=meta.get("lot_reference", ""),
            supplier=meta.get("supplier", ""),
            operator=meta.get("operator", ""),
            declared_variety=meta.get("declared_variety") or "",
            model_name=meta["model"],
            n_received=n_received,
            n_grains=len(grains),
            n_rejected=n_rejected,
            distribution=summary["distribution"],
            dominant_variety=summary["dominant_variety"],
            mean_confidence=summary["mean_confidence"],
            low_confidence_count=summary["low_confidence_count"],
            purity=summary["purity"],
            purity_threshold=summary["purity_threshold"],
            verdict=summary["verdict"],
            verdict_reason=summary["verdict_reason"],
            processing_time_ms=elapsed_ms,
        )
        GrainPrediction.objects.bulk_create(
            [GrainPrediction(inspection=inspection, filename=g["filename"][:255],
                             predicted_class=g["predicted_class"], confidence=g["confidence"],
                             low_confidence=g["low_confidence"], probabilities=g["probabilities"])
             for g in grains],
            batch_size=500,
        )
    return inspection


def inspect_single(image_file, meta: dict) -> dict:
    """Identification d'un grain (+ contrôle optionnel contre une variété déclarée, + explication)."""
    classifier = get_classifier()
    t0 = time.perf_counter()
    try:
        image = _open_image(image_file)
    except Exception:
        raise ValidationError({"image": "Image illisible."})

    result = classifier.predict([image], meta["model"])[0]
    explanation = classifier.explain(image, meta["model"]) if meta.get("explain") else None
    grain = {"filename": image_file.name, **result}

    threshold = 1.0  # pour un grain unique : conforme seulement si c'est la variété déclarée
    declared = meta.get("declared_variety")
    summary = build_summary([grain], classifier.classes, declared, threshold)
    if declared:
        pred, conf = result["predicted_class"], _pct(result["confidence"])
        summary["verdict_reason"] = {
            Inspection.Verdict.CONFORME: f"Le grain correspond à la variété déclarée ({declared}), confiance {conf}.",
            Inspection.Verdict.A_VERIFIER: f"Le grain semble être du {declared}, mais la confiance ({conf}) est "
                                           f"sous le seuil : vérification manuelle recommandée.",
            Inspection.Verdict.NON_CONFORME: f"Grain identifié comme {pred} ({conf}) alors que {declared} est déclaré.",
        }[summary["verdict"]]
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    inspection = _persist(Inspection.Kind.SINGLE, meta, summary, [grain], 1, 0, elapsed_ms)

    probabilities = dict(sorted(result["probabilities"].items(), key=lambda kv: kv[1], reverse=True))
    return {
        "inspection_id": str(inspection.id),
        "created_at": inspection.created_at.isoformat(),
        "model": meta["model"],
        "filename": image_file.name,
        "predicted_class": result["predicted_class"],
        "confidence": result["confidence"],
        "low_confidence": result["low_confidence"],
        "low_confidence_threshold": classifier.low_confidence,
        "probabilities": probabilities,
        "variety_info": VARIETIES.get(result["predicted_class"], {}),
        "declared_variety": meta.get("declared_variety") or None,
        "verdict": summary["verdict"] or None,
        "verdict_reason": summary["verdict_reason"],
        "explanation": explanation,
        "processing_time_ms": elapsed_ms,
    }


def inspect_batch(images, archive, meta: dict) -> dict:
    """Analyse d'un échantillon de grains d'un lot : répartition, pureté et verdict de conformité."""
    classifier = get_classifier()
    cfg = settings.RICE
    t0 = time.perf_counter()

    sources = []
    n_received = len(images or [])
    if images:
        sources.append(_iter_uploaded(images))
    if archive:
        zf, entries = _archive_entries(archive)
        n_received += len(entries)
        sources.append(_iter_archive(zf, entries))
    if n_received == 0:
        raise ValidationError({"detail": "Aucune image trouvée (formats acceptés : "
                                         f"{', '.join(sorted(IMAGE_EXTENSIONS))})."})
    if n_received > cfg["MAX_BATCH_IMAGES"]:
        raise ValidationError({"detail": f"{n_received} images reçues : maximum {cfg['MAX_BATCH_IMAGES']} par lot."})

    grains, rejected, names, buffer = [], [], [], []

    def flush():
        for name, res in zip(names, classifier.predict(buffer, meta["model"])):
            grains.append({"filename": name, **res})
        names.clear()
        buffer.clear()

    # Traitement par paquets : la mémoire reste bornée même pour 1000 images.
    for source in sources:
        for name, image, error in source:
            if error:
                rejected.append({"filename": name, "error": error})
                continue
            names.append(name)
            buffer.append(image)
            if len(buffer) >= classifier.batch_size:
                flush()
    if buffer:
        flush()

    if not grains:
        raise ValidationError({"detail": "Aucune image exploitable dans le lot.", "rejected": rejected})

    threshold = meta.get("purity_threshold") or cfg["DEFAULT_PURITY_THRESHOLD"]
    summary = build_summary(grains, classifier.classes, meta.get("declared_variety"), threshold)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    inspection = _persist(Inspection.Kind.BATCH, meta, summary, grains, n_received, len(rejected), elapsed_ms)

    return {
        "inspection_id": str(inspection.id),
        "created_at": inspection.created_at.isoformat(),
        "lot_reference": meta.get("lot_reference", ""),
        "supplier": meta.get("supplier", ""),
        "model": meta["model"],
        "declared_variety": meta.get("declared_variety") or None,
        "n_received": n_received,
        "n_grains_analyzed": len(grains),
        "n_rejected": len(rejected),
        "rejected": rejected,
        **summary,
        "low_confidence_threshold": classifier.low_confidence,
        "low_confidence_grains": [g for g in grains if g["low_confidence"]],
        "grains": grains,
        "processing_time_ms": elapsed_ms,
        "throughput_img_per_s": round(len(grains) / (elapsed_ms / 1000), 1) if elapsed_ms else None,
    }
