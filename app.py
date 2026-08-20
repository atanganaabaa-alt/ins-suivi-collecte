"""
Tableau de bord — suivi de la collecte d'enquête
Prototype stage INS Cameroun
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from src.indicators import (
    evolution_quotidienne,
    performance_enqueteurs,
    resume_national,
    taux_par_region,
)
from src.load import load_collecte, load_config, load_objectifs

ROOT = Path(__file__).resolve().parent


st.set_page_config(
    page_title="Suivi de collecte | INS",
    page_icon="📊",
    layout="wide",
)

st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;600;700&family=Fraunces:wght@600;700&display=swap');
      html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
      h1, h2, h3 { font-family: 'Fraunces', serif !important; letter-spacing: -0.02em; }
      .block-container { padding-top: 1.5rem; }
      div[data-testid="stMetric"] {
        background: #f3f6f2;
        border: 1px solid #d5e0d0;
        border-radius: 8px;
        padding: 12px 16px;
      }
      .alerte-box {
        background: #fff4e8;
        border-left: 4px solid #c45c26;
        padding: 0.85rem 1rem;
        margin: 0.5rem 0 1rem 0;
      }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def get_data(config_path: str):
    cfg = load_config(config_path)
    collecte = load_collecte(cfg)
    objectifs = load_objectifs(cfg)
    return cfg, collecte, objectifs


cfg, collecte, objectifs = get_data(str(ROOT / "config.yaml"))
seuil = float(cfg["seuils"]["taux_alerte"])
jours_inact = int(cfg["seuils"]["jours_inactivite"])

st.title("Suivi de la collecte")
st.caption(
    f"{cfg['enquete']['nom']} · {cfg['enquete']['code']} · "
    f"{cfg['enquete']['date_debut']} → {cfg['enquete']['date_fin_prevue']}"
)

dates = sorted(collecte["date"].dropna().unique())
date_ref = st.sidebar.date_input(
    "Date de référence",
    value=dates[-1].date() if hasattr(dates[-1], "date") else dates[-1],
    min_value=dates[0].date() if hasattr(dates[0], "date") else dates[0],
    max_value=dates[-1].date() if hasattr(dates[-1], "date") else dates[-1],
)
region_filter = st.sidebar.multiselect(
    "Filtrer les régions",
    options=sorted(objectifs["region"].tolist()),
    default=[],
)
st.sidebar.markdown("---")
st.sidebar.write(f"Seuil d'alerte taux : **{seuil:.0%}**")
st.sidebar.write(f"Inactivité enquêteur : **{jours_inact} jours**")

national = resume_national(collecte, objectifs, date_ref=date_ref)
par_region = taux_par_region(
    collecte, objectifs, date_ref=date_ref, seuil_alerte=seuil
)
evo = evolution_quotidienne(collecte, date_ref=date_ref)
enq = performance_enqueteurs(
    collecte, date_ref=date_ref, jours_inactivite=jours_inact
)

if region_filter:
    par_region = par_region[par_region["region"].isin(region_filter)]
    enq = enq[enq["region"].isin(region_filter)]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Questionnaires soumis", f"{national['soumis']:,}".replace(",", " "))
c2.metric("Objectif national", f"{national['objectif']:,}".replace(",", " "))
c3.metric("Taux de réalisation", f"{national['taux']:.1%}")
c4.metric("Reste à collecter", f"{national['reste']:,}".replace(",", " "))

alertes = par_region[par_region["alerte"]]
if not alertes.empty:
    noms = ", ".join(alertes["region"].tolist())
    st.markdown(
        f'<div class="alerte-box"><strong>Régions en retard</strong> '
        f"(taux &lt; {seuil:.0%}) : {noms}</div>",
        unsafe_allow_html=True,
    )

col_a, col_b = st.columns((1.2, 1))

with col_a:
    st.subheader("Taux de réalisation par région")
    chart_taux = (
        par_region.sort_values("taux")
        .set_index("region")[["taux"]]
        .rename(columns={"taux": "Taux"})
    )
    st.bar_chart(chart_taux, horizontal=True, color="#2f6b4f")
    st.caption(f"Ligne de référence implicite : seuil d'alerte à {seuil:.0%}.")

with col_b:
    st.subheader("Évolution du cumul national")
    chart_evo = evo.set_index("date")[["soumis_cumul"]].rename(
        columns={"soumis_cumul": "Cumul soumis"}
    )
    st.line_chart(chart_evo, color="#2f6b4f")

st.subheader("Détail régional")
affiche = par_region.copy()
affiche["taux"] = affiche["taux"].map(lambda x: f"{x:.1%}")
st.dataframe(
    affiche[
        ["region", "soumis", "objectif_questionnaires", "reste", "taux", "statut"]
    ].rename(
        columns={
            "region": "Région",
            "soumis": "Soumis",
            "objectif_questionnaires": "Objectif",
            "reste": "Reste",
            "taux": "Taux",
            "statut": "Statut",
        }
    ),
    use_container_width=True,
    hide_index=True,
)

st.subheader("Performance des enquêteurs")
inactifs = enq[enq["inactif"]]
if not inactifs.empty:
    st.warning(
        f"{len(inactifs)} enquêteur(s) sans soumission depuis ≥ {jours_inact} jours."
    )

enq_view = enq.copy()
enq_view["derniere_soumission"] = enq_view["derniere_soumission"].astype(str)
st.dataframe(
    enq_view[
        [
            "region",
            "enqueteur_id",
            "soumis",
            "jours_actifs",
            "derniere_soumission",
            "jours_depuis_activite",
            "alerte",
        ]
    ].rename(
        columns={
            "region": "Région",
            "enqueteur_id": "Enquêteur",
            "soumis": "Soumis",
            "jours_actifs": "Jours actifs",
            "derniere_soumission": "Dernière soumission",
            "jours_depuis_activite": "Jours d'inactivité",
            "alerte": "Alerte",
        }
    ),
    use_container_width=True,
    hide_index=True,
)

st.caption(
    "Prototype de stage — Institut National de la Statistique du Cameroun. "
    "Données d'exemple fictives pour démonstration."
)
