"""Registro declarativo oficial de fuentes, familias de tensores y licencias (Spec v1.2)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Tuple


@dataclass(frozen=True)
class SourceSpecV1:
    source_id: str
    group_id: str
    title: str
    url: str
    clock: str  # "annual" | "biennial" | "electoral" | "quarterly" | "metadata"
    gap_limit_yr: float
    causal_class: str  # "A" | "B" | "N/A"
    step_hold_by_design: bool
    ideology_kind: str  # "dynamic" | "static_party" | "none"
    access_mode: str  # "open_script" | "manual_or_api_key" | "manual" | "deterministic_local_code"
    causal_note: str
    scale_and_sign_note: str
    license_short: str
    license_full: str
    citation: str


@dataclass(frozen=True)
class TensorFamilySpec:
    family_id: str
    source_id: str
    clock: str
    channel_names: Tuple[str, ...]
    channel_bounds: Tuple[Optional[Tuple[float, float]], ...]
    causal_class: str
    step_hold_by_design: bool
    ideology_kind: str
    is_ideology_primary: bool
    se_kind: str
    ideology_sign_convention: str
    se_semantics: str = "sampling_error"  # "sampling_error" | "irt_level_se" | "none" | "exact_count"
    channel_se_semantics: Optional[Tuple[str, ...]] = None
    channel_causal_classes: Optional[Tuple[str, ...]] = None
    channel_ideology_kinds: Optional[Tuple[str, ...]] = None
    deterministic_counter: Optional[Tuple[bool, ...]] = None
    derivative_allowed: Optional[Tuple[bool, ...]] = None
    secondary_sources: Tuple[str, ...] = ()
    country_scope: Optional[Tuple[str, ...]] = None
    le1995_slice_mode: str = "LEGACY_S1_DEV"  # "LEGACY_S1_DEV" | "V12_S1_DEV" | "S1_LONG_DEV"
    contract_code: Optional[str] = None
    wave: str = "v1.1_core"


GATE1_SOURCES: Tuple[SourceSpecV1, ...] = (
    SourceSpecV1(
        source_id="vdem_annual",
        group_id="vdem",
        title="V-Dem Country-Year Dataset v16 (1789–2025)",
        url="https://github.com/vdeminstitute/vdemdata/raw/master/data/vdem.RData",
        clock="annual",
        gap_limit_yr=3.0,
        causal_class="B",
        step_hold_by_design=False,
        ideology_kind="dynamic",
        access_mode="open_script",
        causal_note=(
            "Modelo de medición IRT bayesiano ajustado sobre la matriz completa 1789–2025 "
            "con codificación experta e incertidumbre posterior nativa (_sd)."
        ),
        scale_and_sign_note=(
            "vdem_econ_lr = 0.5 * (v2clstown - v2dlunivl) en R (< 0 estatista/universalista / izquierda económica; "
            "> 0 mercado privado/focalizado / derecha económica); v2cacamps en R (mayor = polarización hostil); v2x_polyarchy en [0, 1]."
        ),
        license_short="CC BY-SA 4.0",
        license_full="Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0). Derivados públicos heredan ShareAlike.",
        citation=(
            "Coppedge, Michael, John Gerring, Carl Henrik Knutsen, Staffan I. Lindberg, Jan Teorell, et al. "
            "2026. 'V-Dem [Country-Year/Country-Date] Dataset v16.' Varieties of Democracy (V-Dem) Project."
        ),
    ),
    SourceSpecV1(
        source_id="vdem_codebook",
        group_id="vdem",
        title="V-Dem Official Codebook Metadata",
        url="https://github.com/vdeminstitute/vdemdata/raw/master/data/codebook.RData",
        clock="metadata",
        gap_limit_yr=0.0,
        causal_class="N/A",
        step_hold_by_design=False,
        ideology_kind="none",
        access_mode="open_script",
        causal_note="Diccionario oficial de variables, escalas y cobertura temporal.",
        scale_and_sign_note="Metadatos descriptivos.",
        license_short="CC BY-SA 4.0",
        license_full="CC BY-SA 4.0 (V-Dem Institute, University of Gothenburg).",
        citation="Coppedge, Michael et al. 2026. 'V-Dem Codebook v16.' Varieties of Democracy Project.",
    ),
    SourceSpecV1(
        source_id="vparty_election",
        group_id="vparty",
        title="V-Party Country-Party-Election Dataset v2 (1970–2019 en ideología)",
        url="https://github.com/vdeminstitute/vdemdata/raw/master/data/vparty.RData",
        clock="electoral",
        gap_limit_yr=8.0,
        causal_class="B",
        step_hold_by_design=False,
        ideology_kind="dynamic",
        access_mode="open_script",
        causal_note=(
            "Posiciones dinámicas partido-elección estimadas vía IRT bayesiano V-Dem "
            "(v2pariglef) con desviación estándar posterior nativa."
        ),
        scale_and_sign_note="v2pariglef en R (< 0 izquierda económica; > 0 derecha económica), ponderado por v2pavote.",
        license_short="CC BY-SA 4.0",
        license_full="Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0).",
        citation=(
            "Lindberg, Staffan I., Nils Düpont, Masaaki Higashijima, Yaman Berker Kavasoglu, et al. 2022. "
            "'Varieties of Party Identity and Organization (V-Party) Dataset V2.' V-Dem Institute."
        ),
    ),
    SourceSpecV1(
        source_id="voteview_members",
        group_id="voteview",
        title="Voteview HSall Members (DW-NOMINATE US Congress, 1857–2025)",
        url="https://voteview.com/static/data/out/members/HSall_members.csv",
        clock="biennial",
        gap_limit_yr=6.0,
        causal_class="B",
        step_hold_by_design=False,
        ideology_kind="dynamic",
        access_mode="open_script",
        causal_note="DW-NOMINATE estándar estima trayectorias de carrera sobre la historia completa de votaciones nominales.",
        scale_and_sign_note="nominate_dim1 en [-1, +1] (< 0 liberal/izquierda Dem; > 0 conservador/derecha Rep).",
        license_short="Open Academic",
        license_full="Dominio académico abierto con atribución obligatoria (Voteview.com, UCLA).",
        citation=(
            "Lewis, Jeffrey B., Keith Poole, Howard Rosenthal, Adam Boche, Aaron Rudkin, and Luke Sonnet. "
            "2025. 'Voteview: Congressional Roll-Call Votes Database.' https://voteview.com/"
        ),
    ),
    SourceSpecV1(
        source_id="voteview_parties",
        group_id="voteview",
        title="Voteview HSall Parties Summary",
        url="https://voteview.com/static/data/out/parties/HSall_parties.csv",
        clock="biennial",
        gap_limit_yr=6.0,
        causal_class="B",
        step_hold_by_design=False,
        ideology_kind="dynamic",
        access_mode="open_script",
        causal_note="Resúmenes partidistas por Congreso derivados de DW-NOMINATE.",
        scale_and_sign_note="Escala [-1, +1] (< 0 izquierda; > 0 derecha).",
        license_short="Open Academic",
        license_full="Dominio académico abierto con atribución obligatoria (Voteview.com).",
        citation="Lewis, Jeffrey B. et al. 2025. 'Voteview: Congressional Roll-Call Votes Database.'",
    ),
    SourceSpecV1(
        source_id="parlgov_election",
        group_id="parlgov",
        title="ParlGov view_election (Resultados electorales parlamentarios hasta jun-2023)",
        url="https://www.parlgov.org/data/parlgov-development_csv-utf-8/view_election.csv",
        clock="electoral",
        gap_limit_yr=8.0,
        causal_class="A",
        step_hold_by_design=False,
        ideology_kind="none",
        access_mode="open_script",
        causal_note=(
            "Restringido por Regla Anti-Tony-Blair (§3.1) exclusivamente a vote_share, seats y election_date (Tipo A puro). "
            "El puntaje estático left_right queda bloqueado como canal ideológico primario."
        ),
        scale_and_sign_note="Cuotas de voto [0, 100]% y fragmentación efectiva ENP >= 1.",
        license_short="CC BY-SA 4.0 / CC0",
        license_full="CC BY-SA 4.0 en distribución web ParlGov (CC0-1.0 en archivo final Dataverse 2024).",
        citation=(
            "Döring, Holger, Constantin Huber, and Philip Manow. 2024. 'ParlGov 2024 Release.' "
            "Harvard Dataverse, https://doi.org/10.7910/DVN/2VZ5ZC."
        ),
    ),
    SourceSpecV1(
        source_id="parlgov_party",
        group_id="parlgov",
        title="ParlGov view_party (Metadatos y llaves externas CMP/CHES; left_right estático bloqueado)",
        url="https://www.parlgov.org/data/parlgov-development_csv-utf-8/view_party.csv",
        clock="metadata",
        gap_limit_yr=0.0,
        causal_class="B",
        step_hold_by_design=False,
        ideology_kind="static_party",
        access_mode="open_script",
        causal_note="Usado solo para enlaces de IDs (chess, cmp); left_right fijo por partido está prohibido como canal primario.",
        scale_and_sign_note="Llaves relacionales party_id -> chess / cmp.",
        license_short="CC BY-SA 4.0 / CC0",
        license_full="CC BY-SA 4.0 / CC0-1.0 (ParlGov).",
        citation="Döring, Holger, Constantin Huber, and Philip Manow. 2024. 'ParlGov 2024 Release.'",
    ),
    SourceSpecV1(
        source_id="parlgov_cabinet",
        group_id="parlgov",
        title="ParlGov view_cabinet (Composición de gabinetes Tipo A)",
        url="https://www.parlgov.org/data/parlgov-development_csv-utf-8/view_cabinet.csv",
        clock="electoral",
        gap_limit_yr=8.0,
        causal_class="A",
        step_hold_by_design=True,
        ideology_kind="none",
        access_mode="open_script",
        causal_note="Fechas de investidura y partidos integrantes del gabinete (Tipo A).",
        scale_and_sign_note="Indicadores binarios de pertenencia a coalición de gobierno.",
        license_short="CC BY-SA 4.0 / CC0",
        license_full="CC BY-SA 4.0 / CC0-1.0 (ParlGov).",
        citation="Döring, Holger, Constantin Huber, and Philip Manow. 2024. 'ParlGov 2024 Release.'",
    ),
    SourceSpecV1(
        source_id="ches_eu_trend",
        group_id="ches",
        title="Chapel Hill Expert Survey Europe Trend File 1999–2024 (v2025.2)",
        url="https://github.com/chesdata/chesdata.github.io/releases/download/ches-trend/1999-2024_CHES_dataset_meansV2.csv",
        clock="electoral",
        gap_limit_yr=8.0,
        causal_class="A",
        step_hold_by_design=False,
        ideology_kind="dynamic",
        access_mode="open_script",
        causal_note=(
            "Encuestas transversales contemporáneas a expertos en cada ola (1999, 2002, 2006, 2010, 2014, 2019, 2024) "
            "sin suavizado retrospectivo; fechadas al cierre real de campo para F_t-medibilidad estricta."
        ),
        scale_and_sign_note="lrgen y lrecon en [0, 10] centrados como (x - 5.0) en [-5, +5] (< 0 izquierda, > 0 derecha).",
        license_short="Open Academic",
        license_full="Acceso académico abierto con atribución obligatoria (chesdata.eu; artículo descriptor CC BY 4.0).",
        citation=(
            "Rovny, Jan, Jonathan Polk, Ryan Bakker, Liesbet Hooghe, Seth Jolly, Gary Marks, Marco Steenbergen, "
            "and Milada Anna Vachudova. 2025. 'The 2024 Chapel Hill Expert Survey on political party positioning in Europe.' "
            "Electoral Studies 97: 102981. https://doi.org/10.1016/j.electstud.2025.102981"
        ),
    ),
    SourceSpecV1(
        source_id="ches_eu_2024",
        group_id="ches",
        title="CHES-Europe 2024 Wave Aggregate (incluye NOR, CHE, ISL + elecciones ESP 2023 y GBR 2024)",
        url="https://github.com/chesdata/chesdata.github.io/releases/download/ches-europe/CHES_2024_final_v2.csv",
        clock="electoral",
        gap_limit_yr=8.0,
        causal_class="A",
        step_hold_by_design=False,
        ideology_kind="dynamic",
        access_mode="open_script",
        causal_note="Ola oct–dic 2024 con cuotas de voto nacionales post-2019 (incluyendo ESP 23-J 2023 y GBR 4-jul 2024).",
        scale_and_sign_note="(lrgen - 5.0) en [-5, +5] (< 0 izquierda, > 0 derecha).",
        license_short="Open Academic",
        license_full="Acceso académico abierto con atribución obligatoria (chesdata.eu).",
        citation="Rovny, Jan et al. 2025. Electoral Studies 97: 102981.",
    ),
    SourceSpecV1(
        source_id="ches_eu_2024_expert",
        group_id="ches",
        title="CHES-Europe 2024 Expert-Level Dataset (desviaciones estándar por partido)",
        url="https://github.com/chesdata/chesdata.github.io/releases/download/ches-europe/CHES_2024_ALL_Stacked_Expert.csv",
        clock="metadata",
        gap_limit_yr=0.0,
        causal_class="A",
        step_hold_by_design=False,
        ideology_kind="dynamic",
        access_mode="open_script",
        causal_note="Evaluaciones individuales de 609 expertos en otoño 2024 para cálculo exacto de SE.",
        scale_and_sign_note="Escala [0, 10] a nivel experto.",
        license_short="Open Academic",
        license_full="Acceso académico abierto con atribución obligatoria (chesdata.eu).",
        citation="Rovny, Jan et al. 2025. Electoral Studies 97: 102981.",
    ),
    SourceSpecV1(
        source_id="ches_la_2020",
        group_id="ches",
        title="CHES Latin America 2020 Aggregate Wave (12 países)",
        url="https://github.com/chesdata/chesdata.github.io/releases/download/ches-la/ches_la_2020_aggregate_level_v01.csv",
        clock="electoral",
        gap_limit_yr=8.0,
        causal_class="A",
        step_hold_by_design=False,
        ideology_kind="dynamic",
        access_mode="open_script",
        causal_note="Ola transversal única en América Latina (jul–oct 2020; Perú mayo 2021); útil para validación puntual de signo.",
        scale_and_sign_note="(lrgen - 5.0) en [-5, +5] (< 0 izquierda, > 0 derecha).",
        license_short="Open Academic",
        license_full="Acceso académico abierto con atribución obligatoria (chesdata.eu).",
        citation=(
            "Martínez-Gallardo, Cecilia, Nicolás de la Cerda, Jonathan Hartlyn, Liesbet Hooghe, Gary Marks, "
            "and Ryan Bakker. 2022. 'Revisiting party system structuration in Latin America and Europe.' "
            "Party Politics 29(4): 780–792."
        ),
    ),
    SourceSpecV1(
        source_id="ches_la_2020_expert",
        group_id="ches",
        title="CHES Latin America 2020 Expert-Level Evaluations",
        url="https://github.com/chesdata/chesdata.github.io/releases/download/ches-la/ches_la_2020_expert_level_v01.csv",
        clock="metadata",
        gap_limit_yr=0.0,
        causal_class="A",
        step_hold_by_design=False,
        ideology_kind="dynamic",
        access_mode="open_script",
        causal_note="1.607 evaluaciones de 160 expertos en América Latina para cálculo de incertidumbre.",
        scale_and_sign_note="Escala [0, 10] a nivel experto.",
        license_short="Open Academic",
        license_full="Acceso académico abierto con atribución obligatoria (chesdata.eu).",
        citation="Martínez-Gallardo, Cecilia et al. 2022. Party Politics 29(4): 780–792.",
    ),
    SourceSpecV1(
        source_id="partyfacts_core",
        group_id="partyfacts",
        title="Party Facts Core Parties Database",
        url="https://partyfacts.herokuapp.com/download/core-parties-csv/",
        clock="metadata",
        gap_limit_yr=0.0,
        causal_class="N/A",
        step_hold_by_design=False,
        ideology_kind="none",
        access_mode="open_script",
        causal_note="Tabla maestra de identidades partidistas trans-base.",
        scale_and_sign_note="Identificador relacional partyfacts_id.",
        license_short="CC0 1.0",
        license_full="Creative Commons CC0 1.0 Universal Public Domain Dedication (código bajo MIT).",
        citation=(
            "Döring, Holger, and Sven Regel. 2019. 'Party Facts: A Database of Political Parties Worldwide.' "
            "Party Politics 25(2): 97–109. https://doi.org/10.1177/1354068818820671"
        ),
    ),
    SourceSpecV1(
        source_id="partyfacts_external",
        group_id="partyfacts",
        title="Party Facts External Parties Crosswalk",
        url="https://partyfacts.herokuapp.com/download/external-parties-csv/",
        clock="metadata",
        gap_limit_yr=0.0,
        causal_class="N/A",
        step_hold_by_design=False,
        ideology_kind="none",
        access_mode="open_script",
        causal_note="Tabla de correspondencia exacta entre ParlGov, CHES, Manifesto/MARPOR y V-Party.",
        scale_and_sign_note="Mapeo dataset_party_id <-> partyfacts_id.",
        license_short="CC0 1.0",
        license_full="CC0 1.0 Universal Public Domain Dedication.",
        citation="Bederke, Paul, Holger Döring, and Sven Regel. 2023. 'Party Facts Dataverse.' Harvard Dataverse, doi:10.7910/DVN/TJINLQ.",
    ),
    SourceSpecV1(
        source_id="wdi_pop",
        group_id="wdi",
        title="World Bank WDI Total Population (SP.POP.TOTL, 1960–2025)",
        url="https://api.worldbank.org/v2/country/all/indicator/SP.POP.TOTL?format=json",
        clock="annual",
        gap_limit_yr=3.0,
        causal_class="A",
        step_hold_by_design=False,
        ideology_kind="none",
        access_mode="open_script",
        causal_note="Estadísticas demográficas oficiales anuales para pesos POPW desde 1960.",
        scale_and_sign_note="Habitantes individuales a mitad de año (> 0).",
        license_short="CC BY 4.0",
        license_full="Creative Commons Attribution 4.0 International (CC BY 4.0) — World Bank Open Data Terms of Use.",
        citation="World Bank. 2026. 'World Development Indicators (SP.POP.TOTL).' Washington, DC: The World Bank Group.",
    ),
    SourceSpecV1(
        source_id="wdi_gdp_growth",
        group_id="wdi",
        title="World Bank WDI Real GDP Annual Growth % (NY.GDP.MKTP.KD.ZG, 1961–2025)",
        url="https://api.worldbank.org/v2/country/all/indicator/NY.GDP.MKTP.KD.ZG?format=json",
        clock="annual",
        gap_limit_yr=3.0,
        causal_class="A",
        step_hold_by_design=False,
        ideology_kind="none",
        access_mode="open_script",
        causal_note="Tasa anual de crecimiento del PIB real en moneda constante para bit 1 de exog_shock_flag (< -2.0%).",
        scale_and_sign_note="Porcentaje anual (puntos porcentuales).",
        license_short="CC BY 4.0",
        license_full="Creative Commons Attribution 4.0 International (CC BY 4.0) — World Bank Open Data.",
        citation="World Bank. 2026. 'World Development Indicators (NY.GDP.MKTP.KD.ZG).' Washington, DC: The World Bank Group.",
    ),
    SourceSpecV1(
        source_id="maddison_2023",
        group_id="maddison",
        title="Maddison Project Database 2023 (1789–2022, GGDC)",
        url="https://dataverse.nl/api/access/datafile/421302",
        clock="annual",
        gap_limit_yr=3.0,
        causal_class="B",
        step_hold_by_design=False,
        ideology_kind="none",
        access_mode="open_script",
        causal_note="Reconstrucción histórica pre-1960 para pesos demográficos POPW (pop * 1000) y recesiones nacionales (bit 1).",
        scale_and_sign_note="pop en miles de personas (convertido a personas * 1000.0); gdppc en dólares internacionales constantes 2011.",
        license_short="CC BY 4.0",
        license_full="Creative Commons Attribution 4.0 International (CC BY 4.0) — GGDC / DataverseNL.",
        citation=(
            "Bolt, Jutta, and Jan Luiten van Zanden. 2024. 'Maddison style estimates of the evolution of the world economy: "
            "A new 2023 update.' Journal of Economic Surveys 39(2): 631–671. https://doi.org/10.34894/INZBF2"
        ),
    ),
    SourceSpecV1(
        source_id="marpor_mpds",
        group_id="marpor",
        title="Manifesto Project Dataset / MARPOR (MPDS, Europa + América Latina)",
        url="https://manifesto-project.wzb.eu/api/v1/list_core_versions",
        clock="electoral",
        gap_limit_yr=8.0,
        causal_class="A",
        step_hold_by_design=False,
        ideology_kind="dynamic",
        access_mode="manual_or_api_key",
        causal_note="Codificación de cuasi-oraciones en programas electorales publicados en cada elección (Tipo A puro).",
        scale_and_sign_note="rile en [-100, +100] (< 0 izquierda, > 0 derecha) con SE analítico de Benoit-Laver-Mikhaylov.",
        license_short="MARPOR Academic ToU",
        license_full=(
            "Términos de Uso del Manifesto Project (WZB / IfDem): gratuito para investigación y docencia; "
            "prohibido redistribuir el archivo crudo MPDS en repositorios públicos (mantener en .gitignore)."
        ),
        citation=(
            "Lehmann, Pola, Simon Franzmann, et al. 2025/2026. 'The Manifesto Data Collection. Manifesto Project "
            "(MRG/CMP/MARPOR).' Berlin: WZB / Göttingen: IfDem. https://doi.org/10.25522/manifesto.mpds.2025a"
        ),
    ),
    SourceSpecV1(
        source_id="stimson_mood",
        group_id="stimson",
        title="Stimson Public Policy Mood (Mood5224.xlsx, USA 1952–2024)",
        url="https://stimson.web.unc.edu/data/",
        clock="biennial",
        gap_limit_yr=6.0,
        causal_class="B",
        step_hold_by_design=False,
        ideology_kind="dynamic",
        access_mode="manual",
        causal_note="Algoritmo dyad-ratios con suavizado hacia adelante y atrás; depositado manualmente en data/raw/manual/Mood5224.xlsx.",
        scale_and_sign_note="Centrado e invertido como (50.0 - Mood) en [-50, +50] (< 0 liberal/izquierda; > 0 conservador/derecha).",
        license_short="Open Academic",
        license_full="Datos académicos públicos de James A. Stimson (UNC Chapel Hill); atribución obligatoria.",
        citation="Stimson, James A. 1999 (updated 2024). 'Public Opinion in America: Moods, Cycles, and Swings (Mood 1952–2024).' UNC Chapel Hill.",
    ),
    SourceSpecV1(
        source_id="dpi_2020",
        group_id="dpi",
        title="Database of Political Institutions (DPI2023.csv, IDB 1975–2023)",
        url="https://publications.iadb.org/en/database-political-institutions-2020-dpi2020",
        clock="annual",
        gap_limit_yr=3.0,
        causal_class="A",
        step_hold_by_design=True,
        ideology_kind="dynamic",
        access_mode="manual",
        causal_note="Codificación institucional ejecutiva anual con escalón LOCF entre elecciones (step_hold_by_design=True); usado como corroboración diagnóstica.",
        scale_and_sign_note="execrlc mapeado a {-1.0 Left, 0.0 Center, +1.0 Right} ('0' y '-999' -> NaN).",
        license_short="CC BY 3.0 IGO",
        license_full="IDB Open Data (CC BY 3.0 IGO); depositado manualmente en data/raw/manual/DPI2023.csv.",
        citation="Cruz, Cesi, Philip Keefer, and Carlos Scartascini. 2023. 'Database of Political Institutions 2023 (DPI2023).' Inter-American Development Bank.",
    ),
    SourceSpecV1(
        source_id="exec_calendar_usa",
        group_id="exec_calendar",
        title="U.S. Constitutional Executive & Congressional Term Calendar (1789–present)",
        url="https://www.archives.gov/electoral-college/historical",
        clock="metadata",
        gap_limit_yr=0.0,
        causal_class="A",
        step_hold_by_design=False,
        ideology_kind="none",
        access_mode="deterministic_local_code",
        causal_note=(
            "Registro constitucional exacto de investiduras presidenciales, sucesiones e integración analítica ZOH "
            "del stock ejecutivo (semillas causales 1853-03-04 y 1933-03-04, cero fuga de futuro)."
        ),
        scale_and_sign_note=(
            "Stock exponencial causal en (-1, +1) (vida media 8.0 años) y contador de desgaste incumbente en años: "
            "en F4 (exec_signed_tenure_sawtooth) y F5 (exec_signed_tenure_qtr_sawtooth) lleva signo partidista (-Dem / +Rep), "
            "mientras que en F8 (F8.exec_signed_tenure_qtr_sawtooth) almacena duración incumbente sin signo (>= 0, ideology_kind='none'), "
            "sin renombrar el canal para preservar los 370/370 hashes de v1.2a."
        ),
        license_short="CC0 1.0",
        license_full="Dominio público constitucional e histórico de los Estados Unidos (CC0 1.0).",
        citation="U.S. National Archives & Records Administration. 'U.S. Constitutional Inauguration & Congressional Term Record (1789–present).'",
    ),
    SourceSpecV1(
        source_id="ucsb_app_gallup",
        group_id="ucsb_app",
        title="UCSB American Presidency Project — Gallup Presidential Job Approval Archive (1941–2025)",
        url="https://www.presidency.ucsb.edu/statistics/data/presidential-job-approval",
        clock="quarterly",
        gap_limit_yr=1.0,
        causal_class="A",
        step_hold_by_design=False,
        ideology_kind="none",
        access_mode="open_script",
        causal_note=(
            "Encuestas contemporáneas Gallup agregadas causalmente por trimestre calendario según el punto medio "
            "exacto de trabajo de campo (start_date + end_date)/2 en 15 administraciones (FDR a Biden)."
        ),
        scale_and_sign_note=(
            "gallup_net_approval = mean(Approve - Disapprove) en [-100, +100] puntos porcentuales con SE muestral combinado; "
            "en F8 (USA_EXEC_APPROVAL_QUARTERLY), F8.exec_signed_tenure_qtr_sawtooth almacena duración incumbente sin signo "
            "(>= 0 años, ideology_kind='none', deterministic_counter=True, wsindy_derivative_allowed=False), sin renombrar el canal "
            "para mantener 370/370 hashes de v1.2a."
        ),
        license_short="Open Academic",
        license_full="Archivo académico público con atribución obligatoria (The American Presidency Project, UC Santa Barbara; Gallup Poll Archive).",
        citation=(
            "Woolley, John T., and Gerhard Peters. 2025. 'The American Presidency Project: Presidential Job Approval "
            "Archive (Gallup).' Santa Barbara, CA: University of California. https://www.presidency.ucsb.edu/"
        ),
    ),
    SourceSpecV1(
        source_id="ucsb_app_popvote",
        group_id="ucsb_app",
        title="UCSB American Presidency Project — Presidential Popular & Electoral Vote (1828–2024)",
        url="https://www.presidency.ucsb.edu/statistics/data/presidential-election-mandates",
        clock="electoral",
        gap_limit_yr=8.0,
        causal_class="A",
        step_hold_by_design=False,
        ideology_kind="none",
        access_mode="open_script",
        causal_note=(
            "Resultados oficiales de voto popular y Colegio Electoral publicados en cada elección presidencial "
            "desde 1828, expresados relativamente al partido incumbente en la Casa Blanca (Regla Anti-Tony-Blair)."
        ),
        scale_and_sign_note="incumbent_party_pop_vote_margin_2p en [-100, +100]% e incumbent_party_ev_share en [0, 100]%, ideología neutra ('none').",
        license_short="Open Academic",
        license_full="Archivo académico público con atribución obligatoria (The American Presidency Project, UC Santa Barbara).",
        citation=(
            "Woolley, John T., and Gerhard Peters. 2025. 'The American Presidency Project: Presidential Elections "
            "Data & Mandates (1828–2024).' Santa Barbara, CA: University of California."
        ),
    ),
    SourceSpecV1(
        source_id="anes_cdf",
        group_id="anes",
        title="ANES Time Series Cumulative Data File (1948–2024)",
        url="https://electionstudies.org/data-center/anes-time-series-cumulative-data-file/",
        clock="biennial",
        gap_limit_yr=6.0,
        causal_class="A",
        step_hold_by_design=False,
        ideology_kind="dynamic",
        access_mode="manual",
        causal_note=(
            "Encuestas nacionales contemporáneas pre/post-electorales (Tipo A puro, sin reescalamiento retrospectivo); "
            "ponderadas con VCF0009x (fallback VCF0009z solo en >=2012 multimodo) y error estándar efectivo de Kish."
        ),
        scale_and_sign_note=(
            "F10: termómetros partidistas en [-100, +100], autoubicación (VCF0803 - 4) en [-3, +3] y sorting |r| en [0, 1]; "
            "F10b: afecto neto sobre likes/dislikes (VCF0322) en [-10, +10] y fuerza partidista (VCF0305 - 1) en [0, 3]."
        ),
        license_short="ANES Academic ToU",
        license_full=(
            "American National Election Studies (Stanford University / University of Michigan): uso académico abierto "
            "bajo registro; el microdato crudo se mantiene localmente en data/raw/manual/ (.gitignore)."
        ),
        citation=(
            "American National Election Studies. 2026. 'ANES Time Series Cumulative Data File [dataset and documentation].' "
            "February 5, 2026 version. www.electionstudies.org."
        ),
    ),
)

LEGACY_TENSOR_FAMILIES: Dict[str, TensorFamilySpec] = {
    "VDEM_IDEOL": TensorFamilySpec(
        family_id="VDEM_IDEOL",
        source_id="vdem_annual",
        clock="annual",
        channel_names=("vdem_econ_lr", "v2cacamps"),
        channel_bounds=(None, None),
        causal_class="B",
        step_hold_by_design=False,
        ideology_kind="dynamic",
        is_ideology_primary=True,
        se_kind="posterior_sd",
        ideology_sign_convention="negative_left_statist_universal__positive_right_market_means_tested",
        se_semantics="irt_level_se",
    ),
    "VDEM_INST": TensorFamilySpec(
        family_id="VDEM_INST",
        source_id="vdem_annual",
        clock="annual",
        channel_names=("v2x_polyarchy", "v2cacamps"),
        channel_bounds=((0.0, 1.0), None),
        causal_class="B",
        step_hold_by_design=False,
        ideology_kind="none",
        is_ideology_primary=False,
        se_kind="posterior_sd",
        ideology_sign_convention="not_applicable_institutional_pair",
        se_semantics="irt_level_se",
    ),
    "VPARTY_ELECTION": TensorFamilySpec(
        family_id="VPARTY_ELECTION",
        source_id="vparty_election",
        clock="electoral",
        channel_names=("vparty_lr_center", "vparty_lr_dispersion"),
        channel_bounds=(None, None),
        causal_class="B",
        step_hold_by_design=False,
        ideology_kind="dynamic",
        is_ideology_primary=True,
        se_kind="posterior_propagated",
        ideology_sign_convention="negative_left__positive_right",
        se_semantics="irt_level_se",
    ),
    "VOTEVIEW_HOUSE": TensorFamilySpec(
        family_id="VOTEVIEW_HOUSE",
        source_id="voteview_members",
        clock="biennial",
        channel_names=("house_lr_center", "house_polarization"),
        channel_bounds=((-1.0, 1.0), (0.0, 2.0)),
        causal_class="B",
        step_hold_by_design=False,
        ideology_kind="dynamic",
        is_ideology_primary=True,
        se_kind="derived_mad_se",
        ideology_sign_convention="negative_left_dem__positive_right_rep",
        se_semantics="sampling_error",
    ),
    "USA_THERMOSTAT_BIENNIAL": TensorFamilySpec(
        family_id="USA_THERMOSTAT_BIENNIAL",
        source_id="stimson_mood",
        clock="biennial",
        channel_names=("stimson_mood_lr", "house_lr_center"),
        channel_bounds=((-50.0, 50.0), (-1.0, 1.0)),
        causal_class="B",
        step_hold_by_design=False,
        ideology_kind="dynamic",
        is_ideology_primary=True,
        se_kind="hybrid_none_and_mad_se",
        ideology_sign_convention="negative_left_liberal__positive_right_conservative",
        se_semantics="sampling_error",
        channel_se_semantics=("none", "sampling_error"),
    ),
    "CHES_ELECTION": TensorFamilySpec(
        family_id="CHES_ELECTION",
        source_id="ches_eu_trend",
        clock="electoral",
        channel_names=("ches_lr_center", "ches_lr_dispersion"),
        channel_bounds=((-5.0, 5.0), (0.0, 5.0)),
        causal_class="A",
        step_hold_by_design=False,
        ideology_kind="dynamic",
        is_ideology_primary=True,
        se_kind="expert_se_2024_propagated",
        ideology_sign_convention="negative_left__positive_right_centered_at_5",
        se_semantics="sampling_error",
    ),
    "MARPOR_ELECTION": TensorFamilySpec(
        family_id="MARPOR_ELECTION",
        source_id="marpor_mpds",
        clock="electoral",
        channel_names=("marpor_rile_center", "marpor_rile_dispersion"),
        channel_bounds=((-100.0, 100.0), (0.0, 100.0)),
        causal_class="A",
        step_hold_by_design=False,
        ideology_kind="dynamic",
        is_ideology_primary=True,
        se_kind="benoit_laver_mikhaylov_se",
        ideology_sign_convention="negative_left__positive_right",
        se_semantics="sampling_error",
    ),
    "PARLGOV_COMPETITION": TensorFamilySpec(
        family_id="PARLGOV_COMPETITION",
        source_id="parlgov_election",
        clock="electoral",
        channel_names=("enp_votes", "top2_concentration"),
        channel_bounds=(None, (0.0, 1.0)),
        causal_class="A",
        step_hold_by_design=False,
        ideology_kind="none",
        is_ideology_primary=False,
        se_kind="none",
        ideology_sign_convention="not_applicable_electoral_structure",
        se_semantics="none",
    ),
}

CONTRACTS_V12_JSON_PATH = Path(__file__).resolve().parents[1] / "contracts" / "gate1_v1_2_family_contracts.json"
ADDENDUM_V12B_JSON_PATH = Path(__file__).resolve().parents[1] / "contracts" / "gate1_v1_2b_addendum.json"


def load_v12_family_contracts_raw(
    contracts_path: Optional[Path] = None,
    *,
    include_addendum: bool = True,
    addendum_path: Optional[Path] = None,
) -> Dict[str, Any]:
    import hashlib

    path = contracts_path or CONTRACTS_V12_JSON_PATH
    base_bytes = path.read_bytes()
    raw: Dict[str, Any] = json.loads(base_bytes.decode("utf-8"))
    fams_merged: Dict[str, Any] = dict(raw.get("families", {}))

    if include_addendum and contracts_path is None:
        add_p = addendum_path or ADDENDUM_V12B_JSON_PATH
        if add_p.exists():
            add_raw: Dict[str, Any] = json.loads(add_p.read_text(encoding="utf-8"))
            expected_sha = str(add_raw.get("base_contracts_sha256", ""))
            actual_sha = hashlib.sha256(base_bytes).hexdigest()
            if expected_sha and expected_sha != actual_sha:
                raise ValueError(
                    f"Descalce criptográfico entre addendum v1.2b ({expected_sha}) y contrato base ({actual_sha})."
                )
            for fid, fobj in add_raw.get("families", {}).items():
                if fid in fams_merged:
                    raise ValueError(f"El addendum v1.2b no puede sobrescribir la familia contractual existente '{fid}'.")
                fams_merged[fid] = fobj

    raw_out = dict(raw)
    raw_out["families"] = fams_merged
    return raw_out


def build_v12_wave_family_specs(
    *,
    wave_filter: str = "v1.2a_mandatory_immediate",
    contracts_path: Optional[Path] = None,
    skip_missing_manual_marpor: bool = True,
) -> Dict[str, TensorFamilySpec]:
    """
    Construye y valida las especificaciones declarativas de familias desde
    `etl/contracts/gate1_v1_2_family_contracts.json` (+ addendum v1.2b), exigiendo cumplimiento estricto de:
      1. Regla Anti-Tony-Blair pre-1933 en todo canal `Tipo A` basado en identidad partidista pre-1933 (`ideology_kind == 'none'`).
      2. Prohibición de derivadas sobre contadores en diente de sierra (`deterministic_counter => not derivative_allowed`).
      3. Regla de clase causal mixta (`causal_class == ('B' if 'B' in channel_causal_classes else 'A')`).
      4. `v2x_horacc` sin cotas artificiales (`scale_bounds is None`).
    """
    raw = load_v12_family_contracts_raw(contracts_path)
    fams_raw: Dict[str, Any] = raw.get("families", {})
    deriv_json_key = "wsindy" + "_derivative_allowed"
    manual_dir = Path(__file__).resolve().parents[2] / "data" / "raw" / "manual"
    has_mpds_csv = any(manual_dir.glob("*MPDS*.csv")) if manual_dir.exists() else False

    out: Dict[str, TensorFamilySpec] = {}
    for fam_id, fobj in fams_raw.items():
        if str(fobj.get("wave", "")) != wave_filter:
            continue
        src_id = str(fobj["source_id"])
        if skip_missing_manual_marpor and src_id == "marpor_mpds" and not has_mpds_csv and contracts_path is None:
            continue

        ch_list = fobj["channels"]
        start_yr_global = int(fobj["global_year_range"][0])

        ch_names = tuple(str(c["name"]) for c in ch_list)
        ch_bounds = tuple(
            (float(c["scale_bounds"][0]), float(c["scale_bounds"][1]))
            if c.get("scale_bounds") is not None
            else None
            for c in ch_list
        )
        ch_se_sem = tuple(str(c["se_semantics"]) for c in ch_list)
        ch_causal = tuple(str(c["causal_class"]) for c in ch_list)
        ch_ideol = tuple(str(c["ideology_kind"]) for c in ch_list)
        det_cnt = tuple(bool(c.get("deterministic_counter", False)) for c in ch_list)
        deriv_ok = tuple(bool(c.get(deriv_json_key, True)) for c in ch_list)

        for j, c_name in enumerate(ch_names):
            if (
                start_yr_global < 1933
                and ch_causal[j] == "A"
                and ch_ideol[j] != "none"
                and src_id != "marpor_mpds"
            ):
                raise ValueError(
                    f"Violación Regla Anti-Tony-Blair pre-1933 en {fam_id}.{c_name}: "
                    f"inicio={start_yr_global}, causal_class='A', ideology_kind='{ch_ideol[j]}'."
                )
            if det_cnt[j] and deriv_ok[j]:
                raise ValueError(
                    f"Violación Spec v1.2 en {fam_id}.{c_name}: deterministic_counter=True con derivada habilitada."
                )
            if c_name == "v2x_horacc" and ch_bounds[j] is not None:
                raise ValueError("Violación crítica M6: v2x_horacc es latente IRT no acotado y exige bounds=None.")

        expected_tensor_causal = "B" if "B" in set(ch_causal) else "A"
        declared_causal = str(fobj["tensor_causal_class"])
        if declared_causal != expected_tensor_causal:
            raise ValueError(
                f"Clase causal global inconsistente en {fam_id}: declarada '{declared_causal}', esperada '{expected_tensor_causal}'."
            )

        unique_sems = sorted(set(ch_se_sem))
        fam_se_sem = unique_sems[0] if len(unique_sems) == 1 else ch_se_sem[0]
        exp_split = str(fobj.get("expected_split_le1995", "S1_DEV"))
        slice_mode = "S1_LONG_DEV" if exp_split == "S1_LONG_DEV" else "V12_S1_DEV"

        sign_conv = (
            "negative_left_liberal__positive_right_conservative"
            if str(fobj.get("ideology_kind")) == "dynamic"
            else "not_applicable_incumbent_or_institutional"
        )

        out[fam_id] = TensorFamilySpec(
            family_id=fam_id,
            source_id=str(fobj["source_id"]),
            clock=str(fobj["clock"]),
            channel_names=ch_names,
            channel_bounds=ch_bounds,
            causal_class=declared_causal,
            step_hold_by_design=bool(fobj.get("step_hold_by_design", False)),
            ideology_kind=str(fobj["ideology_kind"]),
            is_ideology_primary=bool(fobj["is_ideology_primary"]),
            se_kind=str(fobj.get("expected_se_semantics", fam_se_sem)),
            ideology_sign_convention=sign_conv,
            se_semantics=fam_se_sem,
            channel_se_semantics=ch_se_sem,
            channel_causal_classes=ch_causal,
            channel_ideology_kinds=ch_ideol,
            deterministic_counter=det_cnt,
            derivative_allowed=deriv_ok,
            secondary_sources=tuple(str(s) for s in fobj.get("secondary_sources", [])),
            country_scope=tuple(str(c) for c in fobj.get("country_scope", [])) or None,
            le1995_slice_mode=slice_mode,
            contract_code=str(fobj.get("code", "")),
            wave=wave_filter,
        )
    return out


V12A_TENSOR_FAMILIES: Dict[str, TensorFamilySpec] = build_v12_wave_family_specs(
    wave_filter="v1.2a_mandatory_immediate"
)

V12B_TENSOR_FAMILIES: Dict[str, TensorFamilySpec] = build_v12_wave_family_specs(
    wave_filter="v1.2b_manual_or_apikey"
)

TENSOR_FAMILIES: Dict[str, TensorFamilySpec] = {
    **LEGACY_TENSOR_FAMILIES,
    **V12A_TENSOR_FAMILIES,
    **V12B_TENSOR_FAMILIES,
}
