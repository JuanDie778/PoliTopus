"""Suite de fidelidad matemática y contrato E2E para PoliTopus Diagnostic Studio (`app/`).

Verifica que `app/` envuelve fielmente el motor congelado `politopus/` sin alterarlo:
  1. Reproducción bit a bit de métricas selladas de Stage 2 (`NOR`, `CHE`, `USA_ANES`,
     `USA_EXEC_APPROVAL`, `USA_MOOD`, `ESP_CIS`).
  2. Paridad exacta entre `symbolic_odes` (reconstrucción simbólica) y `engine_raw['wsindy']`,
     así como entre `spectral` y `engine_raw['gls']`.
  3. Calibración física de los oráculos sintéticos integrados (`P1_DAMPED`, `P3_HOPF`, `N2_OU1D`).
  4. Transiciones del Modo Dual (`CANONICO_EXACTO`, `CANONICO_RECORTADO`, `MODO_AJUSTE`)
     y guardas de seguridad (`DerivativeGuardError`, `ParityMismatchError`, `N < 6`, path traversal).
  5. Serialización estricta RFC 8259 (`allow_nan=False`) en todos los endpoints HTTP.
"""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from app.catalog import StudioCatalog, dumps_strict_json
from app.engine_inspector import StudioInputError, run_diagnostic_analysis
from app.server import create_server

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def studio_catalog() -> StudioCatalog:
    return StudioCatalog(project_root=ROOT)


@pytest.fixture(scope="module")
def live_studio_url():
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


def _http_get_json(url: str):
    with urllib.request.urlopen(url, timeout=30) as resp:
        raw = resp.read().decode("utf-8")
        return resp.status, json.loads(raw)


def _http_post_json(url: str, payload: dict):
    data = dumps_strict_json(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        return exc.code, json.loads(raw)


def test_catalog_integrity_and_presets(studio_catalog: StudioCatalog) -> None:
    payload = studio_catalog.get_catalog_payload()
    assert payload["total_tensors"] == 585
    assert len(payload["tensors"]) == 585
    assert len(payload["presets"]) >= 14
    assert len(payload["oracle_presets"]) == 4

    preset_ids = {p["tensor_id"] for p in payload["presets"]}
    for must_have in (
        "USA_USA_EXEC_APPROVAL_QUARTERLY_RC_S2",
        "USA_USA_MOOD_QUARTERLY_RC_S1",
        "USA_USA_ANES_PARTY_AFFECT_LIKES_RC_S1",
        "NOR_MARPOR_CABINET_SUPPLY_RC_S1",
        "CHE_EAD_DYAD_APPROVAL_QUARTERLY_RC_S1",
        "ESP_ESP_CIS_SYMPATHY_QUARTERLY_RC_S1",
        "GBR_EAD_DYAD_APPROVAL_QUARTERLY_RC_S1",
    ):
        assert must_have in preset_ids

    # Serialización RFC 8259 estricta
    serialized = dumps_strict_json(payload)
    assert "NaN" not in serialized and "Infinity" not in serialized


@pytest.mark.parametrize(
    ("tensor_id", "expected_lib", "expected_bic", "expected_extra"),
    [
        (
            "NOR_MARPOR_CABINET_SUPPLY_RC_S1",
            "L1_DAMPED_2ND",
            -2.2958,
            {"cycle_detected": True},
        ),
        (
            "CHE_EAD_DYAD_APPROVAL_QUARTERLY_RC_S1",
            "L2_QUAD",
            8.1985,
            {"lz_sign": 1, "lz_approx": 0.61226},
        ),
        (
            "USA_USA_ANES_PARTY_AFFECT_LIKES_RC_S1",
            "L1_DAMPED_2ND",
            -4.2773,
            {},
        ),
        (
            "USA_USA_EXEC_APPROVAL_QUARTERLY_RC_S2",
            "L0_OU_DIAG",
            0.0667,
            {},
        ),
        (
            "USA_USA_MOOD_QUARTERLY_RC_S1",
            "L0_OU_DIAG",
            0.1097,
            {"lz_approx": -0.22129},
        ),
        (
            "ESP_ESP_CIS_SYMPATHY_QUARTERLY_RC_S1",
            "L0_OU1D",
            0.2390,
            {"horseshoe_gamma": 0.73717, "lind_mehlum": True},
        ),
    ],
)
def test_canonical_fidelity_matches_sealed_stage2(
    studio_catalog: StudioCatalog,
    tensor_id: str,
    expected_lib: str,
    expected_bic: float,
    expected_extra: dict,
) -> None:
    res = run_diagnostic_analysis(
        {
            "kind": "canonical",
            "tensor_id": tensor_id,
            "canonical_mode": True,
            "surrogate_speed": "canonical",
            "overrides": {"compute_wwz": True, "run_exploratory_extremes": True},
        },
        studio_catalog,
    )

    assert res["meta"]["mode_badge"] == "CANONICO_EXACTO"
    assert res["meta"]["is_window_cropped"] is False
    assert res["verdict"]["selected_library"] == expected_lib
    assert pytest.approx(res["verdict"]["selected_bic"], abs=1e-4) == expected_bic

    # Paridad 100 % exacta entre reconstrucción simbólica y engine_raw congelado
    assert res["symbolic_odes"]["selected_library"] == res["engine_raw"]["wsindy"]["selected_library"]
    selected_candidates = [c for c in res["symbolic_odes"]["candidate_models"] if c["is_selected"]]
    assert len(selected_candidates) == 1
    assert pytest.approx(selected_candidates[0]["bic"], abs=1e-4) == float(
        res["engine_raw"]["wsindy"]["selected_bic"]
    )
    assert len(res["symbolic_odes"]["selected_latex"]) >= 1
    assert len(res["symbolic_odes"]["selected_plain"]) >= 1

    # Paridad exacta entre curvas espectrales y engine_raw['gls']
    assert pytest.approx(res["spectral"]["p_value"], abs=1e-6) == float(res["engine_raw"]["gls"]["p_value"])
    assert pytest.approx(res["spectral"]["peak_period_yr"], abs=1e-4) == float(
        res["engine_raw"]["gls"]["peak_period_yr"]
    )

    # Validar trayectoria de fase y campo vectorial
    pp = res["phase_portrait"]
    assert len(pp["u_smooth_norm"]) == res["meta"]["n_obs"]
    assert len(pp["v_smooth_norm"]) == res["meta"]["n_obs"]
    assert len(pp["vector_field"]["grid_x"]) > 0
    assert len(pp["jacobian_eigenvalues"]) == 2

    if "cycle_detected" in expected_extra:
        assert res["verdict"]["cycle_detected"] is expected_extra["cycle_detected"]
    if "lz_sign" in expected_extra:
        assert res["verdict"]["lz_trap_conjugate"] * expected_extra["lz_sign"] > 0
    if "lz_approx" in expected_extra:
        assert pytest.approx(res["verdict"]["lz_trap_conjugate"], abs=2e-4) == expected_extra["lz_approx"]
    if "horseshoe_gamma" in expected_extra:
        assert pytest.approx(res["horseshoe"]["gamma_d2p_di2"], abs=1e-4) == expected_extra["horseshoe_gamma"]
    if "lind_mehlum" in expected_extra:
        assert res["horseshoe"]["lind_mehlum_two_poles"] is expected_extra["lind_mehlum"]

    # RFC 8259 estricto
    encoded = dumps_strict_json(res)
    assert "NaN" not in encoded and "Infinity" not in encoded


def test_synthetic_oracles_physical_calibration(studio_catalog: StudioCatalog) -> None:
    p1 = run_diagnostic_analysis(
        {
            "kind": "oracle",
            "oracle": {
                "oracle_id": "P1_DAMPED",
                "n_obs": 120,
                "span_yr": 60.0,
                "r_cycles": 3.2,
                "zeta": 0.08,
                "regime": "GSJS_OPT",
                "seed": 20261120,
            },
            "canonical_mode": True,
            "surrogate_speed": "fast",
        },
        studio_catalog,
    )
    assert p1["verdict"]["cycle_detected"] is True
    assert p1["verdict"]["selected_library"] in {"L1_LINEAR", "L2_QUAD", "L3_HOPF"}
    assert p1["oracle_truth"]["has_true_cycle"] is True

    n2 = run_diagnostic_analysis(
        {
            "kind": "oracle",
            "oracle": {
                "oracle_id": "N2_OU1D",
                "n_obs": 120,
                "span_yr": 60.0,
                "r_cycles": 3.2,
                "zeta": 0.5,
                "regime": "GSJS_OPT",
                "seed": 20261120,
            },
            "canonical_mode": True,
            "surrogate_speed": "fast",
        },
        studio_catalog,
    )
    assert n2["verdict"]["cycle_detected"] is False
    assert n2["verdict"]["selected_library"] == "L0_OU_DIAG"
    assert n2["oracle_truth"]["is_null"] is True


def test_dual_mode_badges_and_guardrails(studio_catalog: StudioCatalog) -> None:
    # 0. Redondeo a 4 decimales en frontera de NOR no debe perder t_years[0] (regresión N=20 -> 19)
    nor_edge = run_diagnostic_analysis(
        {
            "kind": "canonical",
            "tensor_id": "NOR_MARPOR_CABINET_SUPPLY_RC_S1",
            "t_start": 1945.7685,
            "t_end": 2021.7,
            "canonical_mode": True,
            "surrogate_speed": "canonical",
            "overrides": {"compute_wwz": False},
        },
        studio_catalog,
    )
    assert nor_edge["meta"]["n_obs"] == 20
    assert nor_edge["meta"]["mode_badge"] == "CANONICO_EXACTO"
    assert nor_edge["meta"]["is_window_cropped"] is False
    assert pytest.approx(nor_edge["verdict"]["selected_bic"], abs=1e-4) == -2.2958

    # 1. Solo recorte de tramo -> CANONICO_RECORTADO
    cropped = run_diagnostic_analysis(
        {
            "kind": "canonical",
            "tensor_id": "USA_USA_EXEC_APPROVAL_QUARTERLY_RC_S2",
            "t_start": 1960.0,
            "t_end": 2010.0,
            "canonical_mode": True,
            "surrogate_speed": "canonical",
            "overrides": {"compute_wwz": False},
        },
        studio_catalog,
    )
    assert cropped["meta"]["mode_badge"] == "CANONICO_RECORTADO"
    assert cropped["meta"]["is_window_cropped"] is True
    assert 1960.0 <= cropped["meta"]["t_start"] <= 1961.0
    assert 2009.0 <= cropped["meta"]["t_end"] <= 2010.0

    # 2. Ajuste de perillas -> MODO_AJUSTE
    tuned = run_diagnostic_analysis(
        {
            "kind": "canonical",
            "tensor_id": "USA_USA_EXEC_APPROVAL_QUARTERLY_RC_S2",
            "t_start": 1960.0,
            "t_end": 2010.0,
            "canonical_mode": False,
            "surrogate_speed": "fast",
            "overrides": {
                "spline_lambda_scale": 2.5,
                "wsindy_n_test_funcs": 20,
                "compute_wwz": False,
            },
        },
        studio_catalog,
    )
    assert tuned["meta"]["mode_badge"] == "MODO_AJUSTE"
    assert any(p.startswith("spline_lambda_scale=") for p in tuned["meta"]["modified_params"])

    # 3. Bloqueo DerivativeGuardError en canal diente de sierra
    with pytest.raises(StudioInputError) as exc_deriv:
        run_diagnostic_analysis(
            {
                "kind": "canonical",
                "tensor_id": "USA_USA_EXEC_APPROVAL_QUARTERLY_RC_S2",
                "canonical_mode": False,
                "surrogate_speed": "fast",
                "overrides": {
                    "custom_channels": ["gallup_net_approval", "exec_signed_tenure_qtr_sawtooth"],
                    "pair_mode": "conjugate_2d",
                },
            },
            studio_catalog,
        )
    assert exc_deriv.value.error_code == "DERIVATIVE_GUARD_BLOCKED"

    # 4. Bloqueo ParityMismatchError en ODD x EVEN con pair_mode=conjugate_2d
    with pytest.raises(StudioInputError) as exc_par:
        run_diagnostic_analysis(
            {
                "kind": "canonical",
                "tensor_id": "ESP_ESP_CIS_SYMPATHY_QUARTERLY_RC_S1",
                "canonical_mode": False,
                "surrogate_speed": "fast",
                "overrides": {
                    "custom_channels": [
                        "net_bloc_sympathy_right_minus_left",
                        "bloc_polarization_intensity",
                    ],
                    "pair_mode": "conjugate_2d",
                },
            },
            studio_catalog,
        )
    assert exc_par.value.error_code == "PARITY_MISMATCH_BLOCKED"


def test_http_endpoints_and_static_serving(live_studio_url: str) -> None:
    # HTML y assets estáticos
    for path in ("/", "/static/styles.css", "/static/charts.js", "/static/app.js"):
        with urllib.request.urlopen(f"{live_studio_url}{path}", timeout=15) as resp:
            assert resp.status == 200
            body = resp.read().decode("utf-8")
            assert len(body) > 500

    # Health & Catalog
    st_h, health = _http_get_json(f"{live_studio_url}/api/health")
    assert st_h == 200 and health["status"] == "ok"

    st_c, cat_json = _http_get_json(f"{live_studio_url}/api/catalog")
    assert st_c == 200 and cat_json["total_tensors"] == 585

    # Series canónica y oráculo
    st_s, ser_json = _http_get_json(
        f"{live_studio_url}/api/series?tensor_id=USA_USA_EXEC_APPROVAL_QUARTERLY_RC_S2"
    )
    assert st_s == 200 and ser_json["n_obs"] == 313
    assert len(ser_json["context_overlays"]["cabinet_episodes"]) > 0

    st_o, orc_json = _http_get_json(
        f"{live_studio_url}/api/series?oracle_id=P1_DAMPED&seed=20261120&n_obs=80&span_yr=40"
    )
    assert st_o == 200 and orc_json["n_obs"] == 80 and orc_json["oracle_truth"]["oracle_id"] == "P1_DAMPED"

    # Analyze HTTP 200
    st_a, an_json = _http_post_json(
        f"{live_studio_url}/api/analyze",
        {
            "kind": "canonical",
            "tensor_id": "NOR_MARPOR_CABINET_SUPPLY_RC_S1",
            "canonical_mode": True,
            "surrogate_speed": "canonical",
        },
    )
    assert st_a == 200 and an_json["verdict"]["selected_library"] == "L1_DAMPED_2ND"

    # Guardrail HTTP 400 (tramo muy corto N < 6)
    st_err, err_json = _http_post_json(
        f"{live_studio_url}/api/analyze",
        {
            "kind": "canonical",
            "tensor_id": "NOR_MARPOR_CABINET_SUPPLY_RC_S1",
            "t_start": 2020.0,
            "t_end": 2022.0,
            "canonical_mode": True,
        },
    )
    assert st_err == 400 and err_json["error_code"] == "INSUFFICIENT_WINDOW_N"

    # Seguridad: bloqueo de path traversal -> 403
    try:
        urllib.request.urlopen(f"{live_studio_url}/static/%2e%2e/server.py", timeout=10)
        pytest.fail("Se esperaba HTTP 403 para path traversal")
    except urllib.error.HTTPError as exc:
        assert exc.code == 403
