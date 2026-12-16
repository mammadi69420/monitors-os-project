"""The two Plotly charts of page 4.  Both use one y-axis, a recessive grid and
the shared palette in theme.py."""
from __future__ import annotations

import plotly.graph_objects as go

from .theme import AXIS, BLUE, FONT, GRID, INK, INK2, STATE_STYLE, SURFACE


def _style(fig: go.Figure, height: int, title: str) -> go.Figure:
    fig.update_layout(
        template="none", height=height,
        title=dict(text=title, font=dict(size=15, color=INK), x=0, xanchor="left",
                   pad=dict(l=18, t=6)),
        font=dict(family=FONT, color=INK, size=13),
        paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
        margin=dict(l=58, r=24, t=64, b=60),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, font=dict(color=INK2)),
        hoverlabel=dict(bgcolor=SURFACE, bordercolor=AXIS, font=dict(color=INK, size=13)),
    )
    fig.update_xaxes(gridcolor=GRID, linecolor=AXIS, zeroline=False, ticks="",
                     tickfont=dict(color=INK2), title_font=dict(color=INK2, size=12))
    fig.update_yaxes(gridcolor=GRID, linecolor=AXIS, zeroline=False, ticks="",
                     tickfont=dict(color=INK2), title_font=dict(color=INK2, size=12))
    return fig


def timeline_fig(segments: list[dict], rows: list[str], x_title: str, title: str) -> go.Figure:
    """State of every philosopher over time.

    segments = [{"row": "P0", "state": "T"|"H"|"E"|"X", "start": a, "end": b}]
    """
    fig = go.Figure()
    for key in ("T", "H", "E", "X"):
        segs = [s for s in segments if s["state"] == key and s["end"] > s["start"]]
        if not segs:
            continue
        colour, _, word = STATE_STYLE[key]
        fig.add_bar(
            orientation="h", name=word,
            y=[s["row"] for s in segs],
            x=[s["end"] - s["start"] for s in segs],
            base=[s["start"] for s in segs],
            marker=dict(color=colour, line=dict(color=SURFACE, width=2)),
            customdata=[[s["start"], s["end"]] for s in segs],
            hovertemplate="<b>%{y}</b> " + word + "<br>from %{customdata[0]:.4g} to "
                          "%{customdata[1]:.4g}<extra></extra>",
        )
    fig.update_layout(barmode="overlay", bargap=0.38)
    _style(fig, height=112 + 34 * len(rows), title=title)
    fig.update_yaxes(categoryorder="array", categoryarray=rows[::-1], showgrid=False)
    fig.update_xaxes(title_text=x_title, rangemode="tozero")
    return fig


def occupancy_fig(times: list[float], counts: list[int], capacity: int) -> go.Figure:
    """Items in the bounded buffer over time (single series: no legend)."""
    fig = go.Figure()
    fig.add_scatter(x=times, y=counts, mode="lines", line=dict(color=BLUE, width=2, shape="hv"),
                    fill="tozeroy", fillcolor="rgba(37,125,224,0.10)",
                    hovertemplate="%{x:.2f} ms<br><b>%{y} items</b><extra></extra>")
    fig.add_hline(y=capacity, line=dict(color=INK2, width=1.5, dash="dot"),
                  annotation_text=f"capacity = {capacity}", annotation_position="top left",
                  annotation_font=dict(color=INK2, size=12))
    _style(fig, height=300, title="Items in the buffer over time")
    fig.update_layout(showlegend=False)
    fig.update_yaxes(title_text="items", dtick=max(1, capacity // 6), range=[0, capacity + 0.6])
    fig.update_xaxes(title_text="time (ms)")
    return fig
