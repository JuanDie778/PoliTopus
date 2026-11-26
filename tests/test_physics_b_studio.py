"""Pruebas E2E HTTP y cortafuegos Sandbox para la pestaña 'Física B' en PoliTopus Studio (`app/`)."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from app.server import create_server

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def studio_base_url():
    server = create_server(host="127.0.0.1", port=0, project_root=ROOT)
    port = int(server.server_address[1])
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5.0)


def _get_json(url: str):
    try:
        with urllib.request.urlopen(url, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
            assert "NaN" not in raw and "Infinity" not in raw
            return resp.status, json.loads(raw)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        return exc.code, json.loads(raw)


def test_studio_html_and_assets_include_physics_b_tab(studio_base_url: str) -> None:
    with urllib.request.urlopen(f"{studio_base_url}/", timeout=15) as resp:
        assert resp.status == 200
        html = resp.read().decode("utf-8")
    for token in (
        "tab-workspace-physics-b",
        "physics-b-workspace",
        "chart-pb-marpor",
        "chart-pb-wear",
        "chart-pb-hazard",
        "chart-pb-era",
        "pb-firewall-badge",
    ):
        assert token in html

    with urllib.request.urlopen(f"{studio_base_url}/static/charts.js", timeout=15) as resp:
        charts_js = resp.read().decode("utf-8")
    for fn in (
        "renderPhysicsBMarporForcing",
        "renderPhysicsBWithinTermWear",
        "renderPhysicsBHazardAndVote",
        "renderPhysicsBPrePost1996",
    ):
        assert fn in charts_js

    with urllib.request.urlopen(f"{studio_base_url}/static/app.js", timeout=15) as resp:
        app_js = resp.read().decode("utf-8")
    assert "/api/physics-b/catalog" in app_js
    assert "/api/physics-b/inspect" in app_js


def test_physics_b_catalog_strict_sandbox_only(studio_base_url: str) -> None:
    status, cat = _get_json(f"{studio_base_url}/api/physics-b/catalog")
    assert status == 200
    fw = cat["firewall_policy"]
    assert fw["allowed_sandbox_iso3"] == ["ESP", "GBR", "NOR", "USA"]
    assert fw["virgin_44_locked"] is True
    assert fw["virgin_44_count"] == 44
    assert fw["non_sandbox_files_opened_count"] == 0
    assert fw["s_times_raw_net_banned"] is True

    sb_ids = [c["id"] for c in cat["sandbox_countries"]]
    assert sb_ids == ["ESP", "GBR", "NOR", "USA"]
    assert len(cat["synthetic_oracles"]) == 4


@pytest.mark.parametrize("iso", ["ESP", "GBR", "NOR", "USA"])
def test_physics_b_inspect_4_sandbox_countries(studio_base_url: str, iso: str) -> None:
    status, data = _get_json(f"{studio_base_url}/api/physics-b/inspect?target={iso}")
    assert status == 200
    assert data["target_id"] == iso
    assert data["kind"] == "sandbox_country"

    fw = data["firewall_audit"]
    assert fw["firewall_intact"] is True
    assert fw["non_sandbox_files_opened_count"] == 0
    assert fw["virgin_44_locked"] is True
    assert set(fw["countries_touched"]).issubset({"ESP", "GBR", "NOR", "USA"})

    # 1. MARPOR centrado
    mp = data["marpor_forcing"]
    assert mp["n_elections"] >= 12
    assert len(mp["delta_r_centered"]) == mp["n_elections"]
    if iso == "ESP":
        yrs_corr = {int(c["calendar_year"]) for c in mp["sign_corrections"]}
        assert 2011 in yrs_corr and 2016 in yrs_corr

    # 2. Desgaste intralegislatura (sin s*raw_net)
    wr = data["within_term_wear"]
    assert wr["s_times_raw_net_banned"] is True
    if iso in ("ESP", "GBR", "USA"):
        assert wr["available"] is True
        assert wr["n_mandates"] >= 6
        assert wr["mean_wear_rate_per_yr"] < 0.0
    else:
        assert wr["available"] is False

    # 3. Hazard electoral y voto (USA con dv_pres corregido y estrato PRES_TERM_LIMITED)
    hz = data["alternation_hazard"]
    assert hz["status"] == "OK"
    assert len(hz["smooth_d_yr"]) == 33
    if iso == "USA":
        assert data["stratum"] == "PRES_TERM_LIMITED"
        assert data["term_limit_confounded"] is True
        # Post-1933 tiene 23 elecciones presidenciales -> 22 diferencias ΔV_inc MISMO PARTIDO en pp!
        assert data["vote_loss"]["n_elections"] == 22
        assert -3.5 < data["vote_loss"]["mean_delta_v_inc"] < -1.5
        pts = data["vote_loss"]["points"]
        by_yr = {int(t): dv for t, dv in zip(pts["t_elec"], pts["delta_v_inc"], strict=True)}
        # Obama 2012 (-1.72 pp) y Dem 2024 (-3.02 pp) perdieron voto vs 2008/2020 (antes np.diff daba signo opuesto!)
        assert by_yr[2012] < 0.0
        assert by_yr[2024] < 0.0
    else:
        assert data["stratum"] == "PARL_NO_TERM_LIMIT"
        assert data["term_limit_confounded"] is False

    # 4. Contraste Pre-1996 vs Post-1996 con Kaplan-Meier real y filtro post-1945 (Anti-Blair GBR<=1944)
    pp = data["pre_post_1996_contrast"]
    assert pp["n_pre1996"] >= 3 and pp["n_post1996"] >= 3
    if iso == "GBR":
        assert pp["survival_source"] == "PARLGOV_SANDBOX_POST1945_GBR"
        assert pp["n_pre1996"] == 19  # 10 gabinetes GBR<=1944 excluidos por Regla Anti-Tony-Blair
    elif iso == "NOR":
        assert pp["survival_source"] == "PARLGOV_SANDBOX_POST1945_NOR"
        assert pp["n_pre1996"] == 23  # 31 gabinetes NOR<=1944 excluidos por homogeneidad posguerra
    assert len(pp["kaplan_meier_pre1996"]["t_yr"]) >= 2
    assert len(pp["kaplan_meier_post1996"]["t_yr"]) >= 2


@pytest.mark.parametrize(
    "oracle_id",
    [
        "P1_PHYSICS_B_MODERATE",
        "N1_MARKOV_MEMORYLESS",
        "N2_CONST_FRICTION_NO_HOOKE",
        "N5_CENSORING_SEPARATION_TRAP",
    ],
)
def test_physics_b_inspect_synthetic_oracles(studio_base_url: str, oracle_id: str) -> None:
    status, data = _get_json(f"{studio_base_url}/api/physics-b/inspect?target={oracle_id}&seed=20261130")
    assert status == 200
    assert data["target_id"] == oracle_id
    assert data["kind"] == "synthetic_oracle"
    assert data["firewall_audit"]["non_sandbox_files_opened_count"] == 0
    assert data["firewall_audit"]["countries_touched"] == []
    assert data["within_term_wear"]["available"] is True
    assert data["alternation_hazard"]["status"] == "OK"
    assert data["alternation_hazard"]["k_weibull_bc"] is not None
    assert data["pre_post_1996_contrast"]["cox_ph_era"]["status"] == "OK"
    bars = data["pre_post_1996_contrast"]["era_comparison_bars"]
    assert len(bars["pre1996"]) == 4 and len(bars["post1996"]) == 4
    # Las barras pre/post-1996 para ΔV_inc y alternancia se calculan por era real (no copias hardcoded)
    assert bars["pre1996"][2] is not None and bars["post1996"][2] is not None
    assert bars["pre1996"][3] is not None and bars["post1996"][3] is not None


def test_physics_b_firewall_edge_case_bypass_attempts(studio_base_url: str) -> None:
    for q in ("deu", "%20DEU%20", "fra", "che"):
        st, err = _get_json(f"{studio_base_url}/api/physics-b/inspect?target={q}")
        assert st == 403 and err["error_code"] == "SANDBOX_FIREWALL_BLOCKED"
    for q in ("../DEU", "DEU/..", "ESP/../../DEU"):
        st, err = _get_json(f"{studio_base_url}/api/physics-b/inspect?target={q}")
        assert st == 404 and err["error_code"] == "UNKNOWN_PHYSICS_B_TARGET"


@pytest.mark.parametrize(
    "virgin_iso",
    ["DEU", "CHE", "COL", "FRA", "SWE", "ARG", "BRA", "AUS", "NLD", "POL", "VEN", "ITA"],
)
def test_physics_b_firewall_hard_blocks_all_virgin_countries_http_403(
    studio_base_url: str, virgin_iso: str
) -> None:
    status, err = _get_json(f"{studio_base_url}/api/physics-b/inspect?target={virgin_iso}")
    assert status == 403
    assert err["error_code"] == "SANDBOX_FIREWALL_BLOCKED"
    assert err["details"]["non_sandbox_files_opened_count"] == 0
    assert err["details"]["virgin_44_locked"] is True


def test_physics_b_bad_requests_error_codes(studio_base_url: str) -> None:
    st1, e1 = _get_json(f"{studio_base_url}/api/physics-b/inspect")
    assert st1 == 400 and e1["error_code"] == "MISSING_PHYSICS_B_TARGET"

    st2, e2 = _get_json(f"{studio_base_url}/api/physics-b/inspect?target=ESP&seed=notanint")
    assert st2 == 400 and e2["error_code"] == "INVALID_SEED"

    st3, e3 = _get_json(f"{studio_base_url}/api/physics-b/inspect?target=NONEXISTENT_OBJECT")
    assert st3 == 404 and e3["error_code"] == "UNKNOWN_PHYSICS_B_TARGET"
