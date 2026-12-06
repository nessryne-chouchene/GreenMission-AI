"""Plotly figures shared by the pages."""
from __future__ import annotations

import plotly.graph_objects as go

from .ui import BRAND


def workflow_gantt(table, title="Workflow — file séquentielle (ordre EDF)", done=None, height=None):
    """Horizontal timeline of the queue: one bar per executed task, deadline markers."""
    fig = go.Figure()
    rows = table[table["status"] == "Exécutée"] if not table.empty else table
    labels = []
    if done:
        t = 0.0
        for d in done.values():
            fig.add_bar(y=[d["task"]], x=[d["time"]], base=[t], orientation="h",
                        marker_color=BRAND["grey"], name="Terminée", showlegend=False,
                        hovertemplate=f"{d['task']}<br>{d['model']}<br>terminée<extra></extra>",
                        text=d["model"], textposition="inside", insidetextanchor="start")
            t += d["time"]
            labels.append(d["task"])
    for r in rows.itertuples():
        fig.add_bar(y=[r.task], x=[r.time], base=[r.start_s], orientation="h",
                    marker_color=BRAND["green"], showlegend=False, text=r.model, textposition="inside",
                    insidetextanchor="start",
                    hovertemplate=(f"<b>{r.task}</b><br>{r.model}<br>début {r.start_s:.1f}s – fin {r.end_s:.1f}s"
                                   f"<br>énergie {r.energy:.3f} Wh<extra></extra>"))
        labels.append(r.task)
        if r.deadline_s == r.deadline_s and r.deadline_s is not None:
            fig.add_scatter(y=[r.task], x=[r.deadline_s], mode="markers", showlegend=False,
                            marker=dict(symbol="line-ns-open", size=18, color=BRAND["red"], line_width=3),
                            hovertemplate=f"délai {r.deadline_s:.0f}s<extra></extra>")
    deferred = table[table["status"] == "Reportée"]["task"].tolist() if not table.empty else []
    fig.update_layout(template="plotly_white", barmode="overlay", title=title, height=height or max(300, 34 * (len(labels) + 2)),
                      xaxis_title="secondes depuis le début de la session", margin=dict(l=10, r=10, t=50, b=40),
                      yaxis=dict(categoryorder="array", categoryarray=labels[::-1]))
    if deferred:
        fig.add_annotation(text="Reportées : " + ", ".join(deferred), xref="paper", yref="paper", x=0, y=-0.18,
                           showarrow=False, font=dict(color=BRAND["amber"]))
    return fig


def budget_bar(consumed: float, planned: float, budget: float | None, unit="Wh", title="Budget énergétique"):
    fig = go.Figure()
    fig.add_bar(x=[consumed], y=[""], orientation="h", name="Consommé", marker_color=BRAND["grey"])
    fig.add_bar(x=[planned], y=[""], orientation="h", name="Planifié", marker_color=BRAND["green"])
    if budget is not None:
        fig.add_vline(x=budget, line_color=BRAND["red"], line_width=3,
                      annotation_text=f"Budget {budget:g} {unit}", annotation_position="top")
    fig.update_layout(barmode="stack", template="plotly_white", height=150, title=title,
                      margin=dict(l=10, r=10, t=40, b=10), legend_orientation="h", xaxis_title=unit)
    return fig
