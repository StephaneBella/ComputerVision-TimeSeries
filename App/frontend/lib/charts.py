"""
Graphiques Plotly — une seule charte pour toute l'application.

Couleurs (palette de référence validée daltonisme) :
  série 1 bleu  #257DE0 -> cours réel / variété déclarée / valeur principale
  série 2 orange #F47230 -> prévision
  gris neutre           -> autres catégories
Traits fins (2 px), marqueurs >= 8 px, grille discrète, un seul axe Y par graphique.
"""
from __future__ import annotations

import plotly.graph_objects as go

BLUE = "#257DE0"
ORANGE = "#F47230"
NEUTRAL = "#B9C1BD"
INK = "#191919"
MUTED = "#666666"
GRID = "#E7E7E7"
AXIS = "#C2C2C2"
FONT = 'Inter, system-ui, -apple-system, "Segoe UI", sans-serif'

PLOTLY_CONFIG = {"displaylogo": False, "displayModeBar": "hover",
                 "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d", "toggleSpikelines"],
                 "locale": "fr"}


def _layout(fig: go.Figure, height: int, title: str = "", legend: bool = True) -> go.Figure:
    fig.update_layout(
        height=height,
        title=dict(text=title, font=dict(size=15, color=INK), x=0, xanchor="left", y=0.98) if title else None,
        margin=dict(l=8, r=16, t=48 if (title or legend) else 12, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, size=13, color=INK),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor="#DDE2DF", font=dict(family=FONT, size=13, color=INK)),
        showlegend=legend,
        legend=dict(orientation="h", x=0, xanchor="left", y=1.02, yanchor="bottom",
                    font=dict(color=MUTED, size=12), bgcolor="rgba(0,0,0,0)"),
        separators=", ",
    )
    fig.update_xaxes(showgrid=False, linecolor=AXIS, ticks="outside", tickcolor=AXIS,
                     tickfont=dict(color=MUTED, size=12), title_font=dict(color=MUTED, size=12))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor=AXIS,
                     tickfont=dict(color=MUTED, size=12), title_font=dict(color=MUTED, size=12))
    return fig


# ---------------------------------------------------------------------- #
# RiceScan
# ---------------------------------------------------------------------- #
def probabilities(probs: dict, predicted: str) -> go.Figure:
    items = sorted(probs.items(), key=lambda kv: kv[1])
    names, values = [k for k, _ in items], [v * 100 for _, v in items]
    fig = go.Figure(go.Bar(
        x=values, y=names, orientation="h",
        marker=dict(color=[BLUE if n == predicted else NEUTRAL for n in names], cornerradius=4),
        text=[f"{v:.2f} %".replace(".", ",") for v in values], textposition="outside",
        textfont=dict(color=INK, size=12), cliponaxis=False,
        hovertemplate="<b>%{y}</b><br>Probabilité : %{x:.3f} %<extra></extra>",
    ))
    fig.update_xaxes(range=[0, 112], ticksuffix=" %", showgrid=True, gridcolor=GRID)
    fig.update_layout(bargap=0.35)
    return _layout(fig, 260, legend=False)


def distribution(dist: dict, declared: str | None) -> go.Figure:
    items = sorted(dist.items(), key=lambda kv: kv[1]["count"])
    names = [k for k, _ in items]
    counts = [v["count"] for _, v in items]
    shares = [v["share"] * 100 for _, v in items]
    highlight = declared or (names[-1] if names else None)
    fig = go.Figure(go.Bar(
        x=counts, y=names, orientation="h",
        marker=dict(color=[BLUE if n == highlight else NEUTRAL for n in names], cornerradius=4),
        text=[f"{c}  ·  {s:.1f} %".replace(".", ",") for c, s in zip(counts, shares)], textposition="outside",
        textfont=dict(color=INK, size=12), cliponaxis=False, customdata=shares,
        hovertemplate="<b>%{y}</b><br>%{x} grain(s)<br>%{customdata:.2f} % de l'échantillon<extra></extra>",
    ))
    fig.update_xaxes(range=[0, max(counts or [1]) * 1.25], showgrid=True, gridcolor=GRID, title="Nombre de grains")
    fig.update_layout(bargap=0.35)
    return _layout(fig, 280, legend=False)


def confidence_histogram(confidences: list[float], threshold: float) -> go.Figure:
    fig = go.Figure(go.Histogram(
        x=[c * 100 for c in confidences], xbins=dict(start=0, end=100.0001, size=2.5),
        marker=dict(color=BLUE, line=dict(color="#FFFFFF", width=2)),
        hovertemplate="Confiance %{x} %<br>%{y} grain(s)<extra></extra>",
    ))
    fig.add_vline(x=threshold * 100, line=dict(color=INK, width=1.5, dash="dot"),
                  annotation=dict(text=f"Seuil {threshold * 100:.0f} %", font=dict(color=MUTED, size=12),
                                  yanchor="top"))
    fig.update_xaxes(range=[max(0, min(confidences or [0]) * 100 - 5), 100.5], ticksuffix=" %", title="Confiance")
    fig.update_yaxes(title="Grains")
    return _layout(fig, 260, legend=False)


# ---------------------------------------------------------------------- #
# Market Desk
# ---------------------------------------------------------------------- #
def forecast(history: list[dict], rows: list[dict], cycle: dict) -> go.Figure:
    fig = go.Figure()
    origin, origin_price = cycle["origin_date"], cycle["origin_price"]
    end = rows[-1]["date"]

    fig.add_vrect(x0=origin, x1=end, fillcolor="#F47230", opacity=0.05, line_width=0, layer="below")

    # 1. Historique jusqu'à l'origine du cycle (contexte du modèle)
    before = [h for h in history if h["date"] <= origin]
    fig.add_trace(go.Scatter(
        x=[h["date"] for h in before], y=[h["price"] for h in before], name="Cours réel (historique)",
        mode="lines", line=dict(color=BLUE, width=2),
        hovertemplate="%{y:.2f} $<extra>Réel</extra>",
    ))

    # 2. Les 20 prédictions, depuis l'origine
    fig.add_trace(go.Scatter(
        x=[origin] + [r["date"] for r in rows], y=[origin_price] + [r["predicted_price"] for r in rows],
        name=f"Prévision ({len(rows)} séances)", mode="lines+markers",
        line=dict(color=ORANGE, width=2, dash="dash"),
        marker=dict(size=8, color=ORANGE, line=dict(color="#FFFFFF", width=2)),
        customdata=[[0]] + [[r["step"]] for r in rows],
        hovertemplate="J+%{customdata[0]} · %{y:.2f} $<extra>Prévision</extra>",
    ))

    # 3. Valeurs réelles déjà connues sur la période prévue (même si moins de 20 séances)
    realized = [r for r in rows if r["actual_price"] is not None]
    if realized:
        fig.add_trace(go.Scatter(
            x=[origin] + [r["actual_date"] or r["date"] for r in realized],   # vraie date de séance
            y=[origin_price] + [r["actual_price"] for r in realized],
            name=f"Valeurs réelles ({len(realized)}/{len(rows)} séances)", mode="lines+markers",
            line=dict(color=BLUE, width=2),
            marker=dict(size=8, color=BLUE, line=dict(color="#FFFFFF", width=2)),
            customdata=[[0, None]] + [[r["step"], r["error_pct"]] for r in realized],
            hovertemplate="J+%{customdata[0]} · %{y:.2f} $<extra>Réel</extra>",
        ))
        last_real = realized[-1]
        fig.add_annotation(x=last_real["actual_date"] or last_real["date"], y=last_real["actual_price"],
                           text=f"Réel J+{last_real['step']}  {last_real['actual_price']:.2f} $",
                           showarrow=False, xanchor="left", yanchor="top", xshift=10, yshift=-4,
                           font=dict(color=INK, size=12))
    fig.add_vline(x=origin, line=dict(color=MUTED, width=1, dash="dot"))
    fig.add_annotation(x=origin, y=1, yref="paper", text="Origine du cycle", showarrow=False,
                       xanchor="right", yanchor="top", xshift=-6, font=dict(color=MUTED, size=11))
    last = rows[-1]
    fig.add_annotation(x=last["date"], y=last["predicted_price"], text=f"J+{last['step']}  {last['predicted_price']:.2f} $",
                       showarrow=False, xanchor="left", xshift=10, font=dict(color=INK, size=12))
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(showspikes=True, spikemode="across", spikethickness=1, spikecolor=AXIS, spikedash="solid")
    fig.update_yaxes(tickprefix="", ticksuffix=" $")
    return _layout(fig, 460)


def cycle_errors(rows: list[dict]) -> go.Figure:
    done = [r for r in rows if r["error_pct"] is not None]
    fig = go.Figure(go.Bar(
        x=[f"J+{r['step']}" for r in done], y=[r["error_pct"] for r in done],
        marker=dict(color=BLUE, cornerradius=4),
        hovertemplate="%{x}<br>Écart prévision − réel : %{y:.2f} %<extra></extra>",
    ))
    fig.add_hline(y=0, line=dict(color=AXIS, width=1))
    fig.update_yaxes(ticksuffix=" %", title="Écart (prévu − réel)")
    return _layout(fig, 260, legend=False)


def cycles_rrmse(cycles: list[dict]) -> go.Figure:
    closed = [c for c in reversed(cycles) if c.get("realized_rrmse") is not None]
    fig = go.Figure(go.Bar(
        x=[c["origin_date"] for c in closed], y=[c["realized_rrmse"] for c in closed],
        marker=dict(color=BLUE, cornerradius=4),
        customdata=[[c["realized_mape"], c["n_realized"]] for c in closed],
        hovertemplate="Cycle du %{x}<br>rRMSE : %{y:.3f}<br>MAPE : %{customdata[0]:.2f} %"
                      "<br>Séances réalisées : %{customdata[1]}<extra></extra>",
    ))
    fig.add_hline(y=1, line=dict(color=INK, width=1.5, dash="dot"),
                  annotation=dict(text="Référence naïve (rRMSE = 1)", font=dict(color=MUTED, size=12),
                                  xanchor="left", x=0, yanchor="bottom"))
    fig.update_xaxes(type="category", title="Date d'origine du cycle")
    fig.update_yaxes(title="rRMSE (plus bas = mieux)", rangemode="tozero")
    return _layout(fig, 300, legend=False)
