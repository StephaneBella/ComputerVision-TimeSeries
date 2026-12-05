"""
Service d'inférence RiceScan.

- Charge à la demande (et une seule fois) les poids entraînés dans le notebook.
- Reproduit exactement le prétraitement d'évaluation du notebook :
  Resize(128x128, bilinéaire) -> [0, 1] -> Normalize(MEAN, STD)
  (implémenté avec PIL + numpy pour ne pas dépendre de torchvision).
- Fournit l'explicabilité : Grad-CAM (CNN) et Attention Rollout (ViT).
"""
from __future__ import annotations

import base64
import io
import json
import logging
import threading
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from django.conf import settings
from PIL import Image

from apps.core.exceptions import ModelUnavailable

from .architectures import DeepCNN, ViT

logger = logging.getLogger(__name__)

DEFAULT_CLASSES = ["Arborio", "Basmati", "Ipsala", "Jasmine", "Karacadag"]

ARCHITECTURES = {
    "DeepCNN": {
        "label": "CNN profond (4 blocs convolutifs)",
        "factory": lambda img_size: DeepCNN(),
        "explainer": "gradcam",
    },
    "DeepCNN_CBAM": {
        "label": "CNN profond + attention CBAM",
        "factory": lambda img_size: DeepCNN(attention=True),
        "explainer": "gradcam",
    },
    "ViT_scratch": {
        "label": "Vision Transformer (entraîné from scratch)",
        "factory": lambda img_size: ViT(img_size=img_size),
        "explainer": "rollout",
    },
}
EXPLAINER_LABELS = {"gradcam": "Grad-CAM", "rollout": "Attention rollout"}


def _resolve_device(name: str) -> torch.device:
    if name == "auto":
        return torch.device("cuda" if torch.cuda.is_available() else "cpu")
    return torch.device(name)


def _clean_state_dict(state: dict) -> dict:
    """Retire les préfixes ajoutés par DataParallel / torch.compile s'il y en a."""
    for prefix in ("module.", "_orig_mod."):
        if state and all(k.startswith(prefix) for k in state):
            state = {k[len(prefix):]: v for k, v in state.items()}
    return state


class RiceClassifier:
    def __init__(self, models_dir: Path, device: str = "auto", low_confidence: float = 0.9, batch_size: int = 64):
        self.models_dir = Path(models_dir)
        self.device = _resolve_device(device)
        self.low_confidence = low_confidence
        self.batch_size = batch_size

        meta = self._read_json("results.json")
        config = meta.get("config", {})
        norm = self._read_json("normalization.json") or config
        if "MEAN" not in norm or "STD" not in norm:
            raise ModelUnavailable(f"Paramètres de normalisation introuvables dans {self.models_dir}.")

        self.classes = list(config.get("CLASSES", DEFAULT_CLASSES))
        self.img_size = int(config.get("IMG_SIZE", 128))
        self.mean = np.asarray(norm["MEAN"], dtype=np.float32).reshape(1, 1, 3)
        self.std = np.asarray(norm["STD"], dtype=np.float32).reshape(1, 1, 3)
        self.metrics = meta.get("results", {})

        self._models: dict[str, torch.nn.Module] = {}
        self._load_lock = threading.Lock()
        self._explain_lock = threading.Lock()

    # ------------------------------------------------------------------ #
    # Chargement
    # ------------------------------------------------------------------ #
    def _read_json(self, name: str) -> dict:
        path = self.models_dir / name
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    @property
    def loaded_models(self) -> list[str]:
        return list(self._models)

    def available_models(self) -> list[str]:
        return [name for name in ARCHITECTURES if (self.models_dir / f"{name}.pt").exists()]

    def get_model(self, name: str) -> torch.nn.Module:
        if name not in ARCHITECTURES:
            raise ModelUnavailable(f"Modèle inconnu : {name}. Choix possibles : {', '.join(ARCHITECTURES)}.")
        if name in self._models:
            return self._models[name]
        with self._load_lock:
            if name not in self._models:
                path = self.models_dir / f"{name}.pt"
                if not path.exists():
                    raise ModelUnavailable(f"Poids introuvables : {path}")
                model = ARCHITECTURES[name]["factory"](self.img_size)
                state = torch.load(path, map_location=self.device, weights_only=True)
                model.load_state_dict(_clean_state_dict(state))
                model.to(self.device).eval()
                self._models[name] = model
                logger.info("Modèle %s chargé sur %s", name, self.device)
        return self._models[name]

    # ------------------------------------------------------------------ #
    # Prétraitement
    # ------------------------------------------------------------------ #
    def _to_array(self, image: Image.Image) -> np.ndarray:
        img = image.convert("RGB").resize((self.img_size, self.img_size), Image.Resampling.BILINEAR)
        return np.asarray(img, dtype=np.float32) / 255.0

    def _to_tensor(self, arrays: list[np.ndarray]) -> torch.Tensor:
        x = (np.stack(arrays) - self.mean) / self.std                   # (B, H, W, 3)
        return torch.from_numpy(np.ascontiguousarray(x.transpose(0, 3, 1, 2))).to(self.device)

    # ------------------------------------------------------------------ #
    # Prédiction
    # ------------------------------------------------------------------ #
    def predict(self, images: list[Image.Image], model_name: str) -> list[dict]:
        model = self.get_model(model_name)
        outputs = []
        with torch.inference_mode():
            for i in range(0, len(images), self.batch_size):
                x = self._to_tensor([self._to_array(im) for im in images[i:i + self.batch_size]])
                outputs.append(F.softmax(model(x).float(), dim=1).cpu().numpy())
        if not outputs:
            return []
        return [self._format(p) for p in np.concatenate(outputs)]

    def _format(self, probs: np.ndarray) -> dict:
        idx = int(probs.argmax())
        confidence = float(probs[idx])
        return {
            "predicted_class": self.classes[idx],
            "confidence": round(confidence, 6),
            "low_confidence": confidence < self.low_confidence,
            "probabilities": {c: round(float(p), 6) for c, p in zip(self.classes, probs)},
        }

    # ------------------------------------------------------------------ #
    # Explicabilité
    # ------------------------------------------------------------------ #
    def explain(self, image: Image.Image, model_name: str) -> dict:
        model = self.get_model(model_name)
        array = self._to_array(image)
        x = self._to_tensor([array])
        kind = ARCHITECTURES[model_name]["explainer"]
        with self._explain_lock:
            heat = self._grad_cam(model, x) if kind == "gradcam" else self._rollout(model, x)
        return {"method": EXPLAINER_LABELS[kind], "image_png_base64": self._overlay(array, heat)}

    @staticmethod
    def _to_heatmap(m: torch.Tensor, x: torch.Tensor) -> np.ndarray:
        m = F.interpolate(m, size=x.shape[-2:], mode="bilinear")[0, 0]
        return ((m - m.min()) / (m.max() - m.min() + 1e-8)).cpu().numpy()

    def _grad_cam(self, model, x):
        feats = {}
        hook = model.features.register_forward_hook(lambda mod, inp, out: feats.update(a=out))
        try:
            with torch.enable_grad():
                out = model(x)
                pred = out.argmax(1).item()
                grad = torch.autograd.grad(out[0, pred], feats["a"])[0]
        finally:
            hook.remove()
        cam = F.relu((grad.mean((2, 3), keepdim=True) * feats["a"]).sum(1, keepdim=True))
        return self._to_heatmap(cam.detach(), x)

    @torch.no_grad()
    def _rollout(self, model, x):
        for b in model.blocks:
            b.keep_attn = True
        try:
            model(x)
            n_tokens = model.blocks[0].attn_weights.shape[-1]
            eye = torch.eye(n_tokens, device=x.device)
            roll = eye
            for b in model.blocks:
                a = b.attn_weights[0] + eye                       # + identité = connexion résiduelle
                roll = (a / a.sum(-1, keepdim=True)) @ roll
        finally:
            for b in model.blocks:
                b.keep_attn, b.attn_weights = False, None
        g = int((n_tokens - 1) ** 0.5)
        return self._to_heatmap(roll[0, 1:].reshape(1, 1, g, g), x)

    @staticmethod
    def _overlay(array: np.ndarray, heat: np.ndarray, size: int = 256) -> str:
        from matplotlib import colormaps

        colored = colormaps["jet"](heat)[..., :3]
        blend = np.clip(0.5 * array + 0.5 * colored, 0, 1)
        img = Image.fromarray((blend * 255).astype(np.uint8)).resize((size, size), Image.Resampling.BILINEAR)
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        return base64.b64encode(buffer.getvalue()).decode("ascii")


# ---------------------------------------------------------------------- #
# Singleton paresseux
# ---------------------------------------------------------------------- #
_classifier: RiceClassifier | None = None
_classifier_lock = threading.Lock()


def get_classifier() -> RiceClassifier:
    global _classifier
    if _classifier is None:
        with _classifier_lock:
            if _classifier is None:
                cfg = settings.RICE
                _classifier = RiceClassifier(
                    models_dir=cfg["MODELS_DIR"],
                    device=cfg["DEVICE"],
                    low_confidence=cfg["LOW_CONFIDENCE_THRESHOLD"],
                    batch_size=cfg["INFERENCE_BATCH_SIZE"],
                )
    return _classifier


def classifier_is_ready() -> list[str]:
    """Noms des modèles déjà chargés en mémoire (sans déclencher de chargement)."""
    return _classifier.loaded_models if _classifier is not None else []
