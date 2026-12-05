"""Composants visuels partagés : chargement du style, icônes, en-têtes, badges de statut, formatage FR."""
from __future__ import annotations

from datetime import date, datetime
from html import escape
from pathlib import Path

import streamlit as st

CSS_DIR = Path(__file__).resolve().parent.parent / "assets" / "css"
CSS_FILES = ["style.css", "animations.css"]

# Statuts (réservés aux verdicts, toujours accompagnés d'une icône + d'un libellé).
# Les icônes sont des noms Material Symbols (https://fonts.google.com/icons).
STATUS = {
    "CONFORME": {"label": "Conforme", "icon": "check_circle", "fg": "#006C10", "bg": "#E9F7EC", "border": "#0AAC23"},
    "A_VERIFIER": {"label": "À vérifier", "icon": "error", "fg": "#7A5200", "bg": "#FFF6E0", "border": "#FBB315"},
    "NON_CONFORME": {"label": "Non conforme", "icon": "cancel", "fg": "#A32122", "bg": "#FDECEC", "border": "#DC3C3D"},
    "NEUTRE": {"label": "Identification seule", "icon": "info", "fg": "#3D4A44", "bg": "#EEF1EF",
               "border": "#9AA6A0"},
}
DIRECTION = {
    "HAUSSE": {"label": "Hausse attendue", "icon": "trending_up", "fg": "#006C10", "bg": "#E9F7EC",
               "border": "#0AAC23"},
    "BAISSE": {"label": "Baisse attendue", "icon": "trending_down", "fg": "#A32122", "bg": "#FDECEC",
               "border": "#DC3C3D"},
    "NEUTRE": {"label": "Stabilité attendue", "icon": "trending_flat", "fg": "#3D4A44", "bg": "#EEF1EF",
               "border": "#9AA6A0"},
}


def _stylesheet() -> str:
    # Relu à chaque affichage (fichiers légers) : une modification du CSS est visible au simple rafraîchissement.
    css = "\n".join((CSS_DIR / name).read_text(encoding="utf-8") for name in CSS_FILES)
    return f"<style>\n{css}\n</style>"


def apply_style() -> None:
    """Injecte assets/css/style.css + assets/css/animations.css."""
    st.markdown(_stylesheet(), unsafe_allow_html=True)


def icon(name: str, extra_class: str = "") -> str:
    """Icône Material Symbols utilisable dans du HTML (ex. icon('check_circle'))."""
    return f'<span class="ogt-icon {extra_class}" aria-hidden="true">{escape(name)}</span>'


def page_header(title: str, subtitle: str = "", eyebrow: str = "") -> None:
    html = ""
    if eyebrow:
        html += f'<div class="ogt-eyebrow">{escape(eyebrow)}</div>'
    html += f'<div class="ogt-title">{escape(title)}</div>'
    if subtitle:
        html += f'<div class="ogt-subtitle">{escape(subtitle)}</div>'
    st.markdown(html, unsafe_allow_html=True)


def section(title: str, hint: str = "") -> None:
    small = f"<small>{escape(hint)}</small>" if hint else ""
    st.markdown(f'<div class="ogt-section">{escape(title)}{small}</div>', unsafe_allow_html=True)


def _style(spec_map: dict, key: str) -> dict:
    return spec_map.get(key) or spec_map["NEUTRE"]


def badge_html(key: str, spec_map: dict = STATUS, label: str | None = None) -> str:
    s = _style(spec_map, key)
    return (f'<span class="ogt-badge" style="color:{s["fg"]};background:{s["bg"]};border-color:{s["border"]}">'
            f'{icon(s["icon"])}{escape(label or s["label"])}</span>')


def badge(key: str, spec_map: dict = STATUS, label: str | None = None) -> None:
    st.markdown(badge_html(key, spec_map, label), unsafe_allow_html=True)


def banner(key: str, title: str, detail: str = "", spec_map: dict = STATUS) -> None:
    s = _style(spec_map, key)
    st.markdown(
        f'<div class="ogt-banner" style="background:{s["bg"]};border-color:{s["border"]};color:{s["fg"]}">'
        f'{icon(s["icon"])}<div><div class="t">{escape(title)}</div>'
        f'<div class="d">{escape(detail)}</div></div></div>',
        unsafe_allow_html=True,
    )


def key_values(rows: list[tuple[str, str]]) -> None:
    body = "".join(f'<div class="k">{escape(k)}</div><div class="v">{escape(str(v))}</div>' for k, v in rows)
    st.markdown(f'<div class="ogt-kv">{body}</div>', unsafe_allow_html=True)


def purity_gauge(purity: float, threshold: float, verdict: str) -> None:
    s = _style(STATUS, verdict)
    st.markdown(
        f'<div class="ogt-gauge"><div class="fill" style="width:{purity * 100:.2f}%;background:{s["border"]}"></div>'
        f'<div class="mark" style="left:{threshold * 100:.2f}%"></div></div>'
        f'<div class="ogt-gauge-legend"><span>0 %</span>'
        f'<span>Seuil contractuel : {pct(threshold)}</span><span>100 %</span></div>',
        unsafe_allow_html=True,
    )


def cycle_steps(done: int, total: int = 20) -> None:
    def cls(i: int) -> str:
        return "done" if i < done else "current" if i == done else ""

    cells = "".join(f'<span class="{cls(i)}" style="--i:{i}"></span>' for i in range(total))
    st.markdown(f'<div class="ogt-steps" style="grid-template-columns:repeat({total},1fr)">{cells}</div>',
                unsafe_allow_html=True)


def steps(items: list[tuple[str, str]]) -> None:
    """Liste d'étapes numérotées « 1 · titre — explication »."""
    body = "".join(
        f'<div class="ogt-step"><div class="n">{i}</div><div><div class="t">{escape(t)}</div>'
        f'<div class="d">{escape(d)}</div></div></div>'
        for i, (t, d) in enumerate(items, start=1)
    )
    st.markdown(body, unsafe_allow_html=True)


def legend_rows(rows: list[tuple[str, str]], spec_map: dict = STATUS) -> None:
    """Badge de statut + signification, ligne par ligne."""
    body = "".join(f'<div class="ogt-legend-row">{badge_html(k, spec_map)}<span class="d">{escape(d)}</span></div>'
                   for k, d in rows)
    st.markdown(body, unsafe_allow_html=True)


def tip(text: str) -> None:
    st.markdown(f'<div class="ogt-tip">{icon("lightbulb")}<span>{escape(text)}</span></div>',
                unsafe_allow_html=True)


def footer() -> None:
    st.markdown('<div class="ogt-footer"><span>Oryza Global Trading — Plateforme interne</span>'
                '<span>Usage réservé au personnel OGT</span></div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------- #
# Formatage (conventions françaises)
# ---------------------------------------------------------------------- #
def num(x, digits: int = 2) -> str:
    if x is None:
        return "—"
    return f"{x:,.{digits}f}".replace(",", " ").replace(".", ",")


def pct(x, digits: int = 1, signed: bool = False) -> str:
    if x is None:
        return "—"
    value = x * 100
    sign = "+" if signed and value > 0 else ""
    return f"{sign}{num(value, digits)} %"


def pct_points(x, digits: int = 2, signed: bool = True) -> str:
    """Valeur déjà exprimée en pourcentage."""
    if x is None:
        return "—"
    sign = "+" if signed and x > 0 else ""
    return f"{sign}{num(x, digits)} %"


def money(x, digits: int = 2) -> str:
    return "—" if x is None else f"{num(x, digits)} $"


def integer(x) -> str:
    return "—" if x is None else f"{int(x):,}".replace(",", " ")


def day(value) -> str:
    if not value:
        return "—"
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if isinstance(value, datetime):
        return value.strftime("%d/%m/%Y %H:%M")
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    return str(value)


def short_date(value: str) -> str:
    return date.fromisoformat(value[:10]).strftime("%d/%m/%Y") if value else "—"
