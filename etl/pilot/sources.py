"""Registro declarativo de fuentes evaluadas en el ETL Piloto (USA, GBR, ESP, COL)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

PILOT_COUNTRIES: Tuple[str, ...] = ("USA", "GBR", "ESP", "COL")


@dataclass(frozen=True)
class SourceSpec:
    source_id: str
    group_id: str
    title: str
    url: str
    filename: str
    clock: str  # "annual" | "biennial" | "electoral" | "metadata"
    gap_limit_yr: float
    causal_class: str  # "A" | "B" | "A/B" | "N/A"
    causal_note: str
    access_mode: str  # "open_script" | "manual" | "api_key"
    license_note: str
    manual_glob: str = ""


PILOT_SOURCES: Tuple[SourceSpec, ...] = (
    SourceSpec(
        source_id="voteview_members",
        group_id="voteview",
        title="Voteview HSall Members (DW-NOMINATE Congress 1–present)",
        url="https://voteview.com/static/data/out/members/HSall_members.csv",
        filename="HSall_members.csv",
        clock="biennial",
        gap_limit_yr=6.0,
        causal_class="B",
        causal_note=(
            "DW-NOMINATE estándar estima trayectorias lineales de carrera usando todas las "
            "votaciones históricas hasta el presente (F_T-medible)."
        ),
        access_mode="open_script",
        license_note="Dominio académico abierto (Lewis, Poole, Rosenthal et al., Voteview.com).",
    ),
    SourceSpec(
        source_id="voteview_parties",
        group_id="voteview",
        title="Voteview HSall Parties Summary",
        url="https://voteview.com/static/data/out/parties/HSall_parties.csv",
        filename="HSall_parties.csv",
        clock="biennial",
        gap_limit_yr=6.0,
        causal_class="B",
        causal_note="Agregados por partido derivados de DW-NOMINATE global (F_T-medible).",
        access_mode="open_script",
        license_note="Dominio académico abierto (Voteview.com).",
    ),
    SourceSpec(
        source_id="parlgov_election",
        group_id="parlgov",
        title="ParlGov view_election (Resultados electorales parlamentarios)",
        url="https://www.parlgov.org/data/parlgov-development_csv-utf-8/view_election.csv",
        filename="view_election.csv",
        clock="electoral",
        gap_limit_yr=10.0,
        causal_class="A/B",
        causal_note=(
            "Cuotas de voto/escaños y fechas son estrictamente Tipo A; el puntaje ideológico "
            "left_right del partido es estático multi-década (Tipo B/invariante)."
        ),
        access_mode="open_script",
        license_note="CC BY-SA 4.0 (Döring, Huber & Manow, ParlGov).",
    ),
    SourceSpec(
        source_id="parlgov_party",
        group_id="parlgov",
        title="ParlGov view_party (Posiciones estáticas de expertos por partido)",
        url="https://www.parlgov.org/data/parlgov-development_csv-utf-8/view_party.csv",
        filename="view_party.csv",
        clock="electoral",
        gap_limit_yr=10.0,
        causal_class="B",
        causal_note="Promedios fijos de encuestas de expertos a lo largo de la vida del partido.",
        access_mode="open_script",
        license_note="CC BY-SA 4.0 (ParlGov).",
    ),
    SourceSpec(
        source_id="parlgov_cabinet",
        group_id="parlgov",
        title="ParlGov view_cabinet (Composición de gabinetes)",
        url="https://www.parlgov.org/data/parlgov-development_csv-utf-8/view_cabinet.csv",
        filename="view_cabinet.csv",
        clock="electoral",
        gap_limit_yr=10.0,
        causal_class="A/B",
        causal_note="Fechas y partidos en gabinete son Tipo A; ideología left_right asociada es fija por partido.",
        access_mode="open_script",
        license_note="CC BY-SA 4.0 (ParlGov).",
    ),
    SourceSpec(
        source_id="vdem_annual",
        group_id="vdem",
        title="V-Dem Country-Year Dataset (vdeminstitute/vdemdata oficial)",
        url="https://github.com/vdeminstitute/vdemdata/raw/master/data/vdem.RData",
        filename="vdem.RData",
        clock="annual",
        gap_limit_yr=3.0,
        causal_class="B",
        causal_note=(
            "Modelo de medición IRT bayesiano ajustado sobre la matriz completa 1789–presente "
            "con codificación experta retrospectiva e incertidumbre posterior (_sd, _codelow, _codehigh)."
        ),
        access_mode="open_script",
        license_note="CC BY-SA 4.0 (V-Dem Institute, University of Gothenburg).",
    ),
    SourceSpec(
        source_id="vparty_election",
        group_id="vparty",
        title="V-Party Country-Party-Election Dataset (vdeminstitute/vdemdata oficial)",
        url="https://github.com/vdeminstitute/vdemdata/raw/master/data/vparty.RData",
        filename="vparty.RData",
        clock="electoral",
        gap_limit_yr=10.0,
        causal_class="B",
        causal_note=(
            " Posiciones dinámicas partido-elección estimadas vía IRT bayesiano V-Dem "
            "(v2pariglef, v2xpa_popul) con errores estándar posteriores nativos."
        ),
        access_mode="open_script",
        license_note="CC BY-SA 4.0 (V-Dem Institute — Varieties of Party Identity and Organization).",
    ),
    SourceSpec(
        source_id="vdem_codebook",
        group_id="vdem",
        title="V-Dem Official Codebook Metadata (vdemdata)",
        url="https://github.com/vdeminstitute/vdemdata/raw/master/data/codebook.RData",
        filename="codebook.RData",
        clock="metadata",
        gap_limit_yr=0.0,
        causal_class="N/A",
        causal_note="Diccionario oficial de variables y convenciones temporales.",
        access_mode="open_script",
        license_note="CC BY-SA 4.0 (V-Dem Institute).",
    ),
    SourceSpec(
        source_id="stimson_mood",
        group_id="stimson",
        title="Stimson Public Policy Mood (USA, 1952–presente)",
        url="https://stimson.web.unc.edu/data/",
        filename="Mood_manual.xlsx",
        clock="annual",
        gap_limit_yr=3.0,
        causal_class="B",
        causal_note=(
            "Algoritmo dyad-ratios de Stimson aplica suavizado exponencial hacia adelante y atrás "
            "(forward/backward); requiere re-estimación causal para uso Tipo A estricto."
        ),
        access_mode="manual",
        license_note="Uso académico público; servidor UNC devuelve HTTP 403 a clientes automatizados.",
        manual_glob="*[Mm]ood*.*",
    ),
    SourceSpec(
        source_id="dpi_2020",
        group_id="dpi",
        title="Database of Political Institutions 2020 (IDB, 1975–2020)",
        url="https://publications.iadb.org/en/database-political-institutions-2020-dpi2020",
        filename="DPI2020_manual.csv",
        clock="annual",
        gap_limit_yr=3.0,
        causal_class="A",
        causal_note="Codificación institucional objetiva anual (ejecutivo/legislativo), pero escalón LOCF entre elecciones.",
        access_mode="manual",
        license_note="IDB Open Data; WAF devuelve HTTP 403 a descargas por script.",
        manual_glob="*DPI*.*",
    ),
    SourceSpec(
        source_id="marpor_api",
        group_id="marpor",
        title="Manifesto Project Dataset / MARPOR (WZB Berlin)",
        url="https://manifesto-project.wzb.eu/api/v1/list_core_versions",
        filename="MPDataset_api_key_required.csv",
        clock="electoral",
        gap_limit_yr=10.0,
        causal_class="A",
        causal_note=(
            "Conteos cuasi-oraciones de programas publicados en la elección (Tipo A puro); "
            "incluye expansión Sudamérica con cobertura de Colombia."
        ),
        access_mode="api_key",
        license_note="Requiere cuenta registrada y API key personal en manifesto-project.wzb.eu.",
    ),
)
