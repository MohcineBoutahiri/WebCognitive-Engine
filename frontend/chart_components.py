"""Figures Plotly pures, testables sans serveur ni base de données."""
import html
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

PALETTE = ["#1762C4", "#127C8A", "#6656A6", "#596C83"]


class ChartComponents:
    @staticmethod
    def _style(figure: go.Figure, title: str) -> go.Figure:
        figure.update_layout(title=None, template="plotly_white", font={"family": "Arial, sans-serif", "size": 13, "color": "#172B46"},
                             margin={"l": 12, "r": 24, "t": 25, "b": 55}, height=360,
                             paper_bgcolor="rgba(0,0,0,0)", colorway=PALETTE,
                             plot_bgcolor="rgba(0,0,0,0)", separators=", ",
                             legend={"orientation": "h", "y": -0.12, "x": 0},
                             hoverlabel={"font_size": 14}, meta={"accessible_title": title})
        figure.update_xaxes(automargin=True, gridcolor="#E2E8F1", zeroline=False)
        figure.update_yaxes(automargin=True, gridcolor="#E2E8F1", zeroline=False)
        return figure

    def formats(self, rows: list[dict]) -> go.Figure:
        frame = pd.DataFrame(rows)
        fig = px.pie(frame[frame.documents > 0], names="format", values="documents", hole=.62,
                     color="format", color_discrete_map=dict(zip(("PDF", "HTML", "DOCX", "TXT"), PALETTE)))
        fig.update_traces(textinfo="label+percent", textposition="inside", insidetextfont={"color": "white"},
                          hovertemplate="%{label} : %{value} documents (%{percent})<extra></extra>")
        return self._style(fig, "Répartition des documents par format")

    def volumes(self, rows: list[dict]) -> go.Figure:
        fig = px.bar(pd.DataFrame(rows), x="format", y="characters", text_auto=".3s", color_discrete_sequence=PALETTE,
                     labels={"format": "Format", "characters": "Texte nettoyé (caractères)"})
        return self._style(fig, "Volume textuel par format")

    def document_bars(self, rows: list[dict], value: str = "chunks") -> go.Figure:
        frame = pd.DataFrame(rows).copy()
        # Les noms documentaires sont des données, jamais du HTML actif.
        frame["document"] = frame.document.map(html.escape)
        fig = px.bar(frame.iloc[::-1], y="document", x=value, orientation="h", color_discrete_sequence=PALETTE,
                     labels={"document": "", value: {"chunks": "Chunks (nombre)", "characters": "Texte nettoyé (caractères)",
                                                      "occurrences": "Occurrences (nombre)"}[value]})
        fig.update_yaxes(tickmode="array", tickvals=frame.document,
                         ticktext=[x[:38] + "…" if len(x) > 39 else x for x in frame.document])
        self._style(fig, "Comparaison des documents")
        fig.update_layout(height=max(360, len(rows)*26+70), margin={"l": 12, "r": 24, "t": 15, "b": 45})
        return fig

    def chunk_histogram(self, rows: list[dict]) -> go.Figure:
        # Histogramme pondéré : mêmes effectifs que la liste complète, transfert plus petit.
        frame = pd.DataFrame(rows)
        fig = go.Figure(go.Histogram(x=frame.length, y=frame["count"], histfunc="sum", xbins={"size": 25},
                                    marker_color=PALETTE[0], hovertemplate="Longueur : %{x} caractères<br>Chunks : %{y}<extra></extra>"))
        fig.update_layout(xaxis_title="Longueur du chunk (caractères)", yaxis_title="Chunks (nombre)", bargap=.07)
        return self._style(fig, "Distribution des longueurs de chunks")

    def keywords(self, rows: list[dict]) -> go.Figure:
        frame = pd.DataFrame(rows).iloc[::-1]
        fig = px.bar(frame, y="keyword", x="occurrences", orientation="h", color_discrete_sequence=PALETTE,
                     labels={"keyword": "Terme normalisé", "occurrences": "Occurrences (nombre)", "documents": "Documents", "per_10000_tokens": "Pour 10 000 tokens"},
                     hover_data=["documents", "per_10000_tokens"])
        self._style(fig, "Fréquence des mots-clés")
        fig.update_layout(height=max(360, len(rows)*23+60))
        return fig

    def configurations(self, rows: list[dict]) -> go.Figure:
        fig = px.bar(pd.DataFrame(rows), x="configuration", y="chunks", text="chunks", color_discrete_sequence=PALETTE,
                     labels={"configuration": "Taille / chevauchement (caractères)", "chunks": "Chunks (nombre)"})
        return self._style(fig, "Comparaison des configurations historiques")
