"""Batería programática Red Team `Gate 1 v2.0` (`V16–V20`) + verificación de inmutabilidad `v1.2b`."""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from etl.connectors.marpor import lookup_causal_party_manifesto
from etl.core.bloc_sign import LookAheadViolationError, resolve_dynamic_bloc_sign
from etl.core.redteam import run_quarantine_red_team_suite
from etl.core.splits import (
    QuarantineViolationError,
    load_for_gate,
    verify_splits_manifest_seal,
    write_splits_manifest_with_seal,
)


def run_redteam_v2_suite(
    *,
    project_root: Path,
    manifest_v2_path: Path,
    manifest_v12_path: Path | None = None,
) -> Dict[str, Any]:
    """
    Ejecuta los 5 vectores `v2.0` (`V16–V20`) exigidos en Ronda 5 y `PLIEGO_GATE1_V2_0_GLOBAL.md` §3.3:
      - `V16`: Anti-look-ahead (`t_manifesto > t_cab` lanza `LookAheadViolationError`) + cuarentena `ESP` v2.0 en `G2`.
      - `V17`: Anti-interpolación `EAD` (`0` trimestres imputados) + anti-concatenación desempleo `WDI`
               (`wdi_unemp_ilo_pct` sin valores `< 1991`, columna separada de `wdi_unemp_nat_pct`) + cuarentena `COL` v2.0 en `G2`.
      - `V18`: Anti-Tony-Blair `COL 1958–1974` (`ideology_kind='none'`, `bloc_sign=None`, pacto `1962/1966/1970`) y
               `GBR <= 1944` (`ideology_kind='none'`, `bloc_sign=None`) + cuarentena `GBR_POLICY_MOOD_ANNUAL` completo (`>= 1996`) en `G2`.
      - `V19`: Paridad homogénea + `deterministic_counter` en `EAD` (`exec_unsigned_tenure_qtr_sawtooth >= 0`,
               `wsindy_derivative_allowed=False`) + bloqueo de fila infiltrada `1944` / `1996` en
               `cabinet_episodes_s1_dev.parquet` y `wdi_macro_s1_dev.parquet` (`QuarantineViolationError`).
      - `V20`: Inmutabilidad bit a bit (`SHA-256` exacto de fichero) de los `375/375` `.npz` de `v1.2b`
               y verificación del sello intacto de `splits_manifest.json` (`v1.2b`).
    """
    root = project_root.resolve()
    m_v2 = manifest_v2_path.resolve()
    m_v12 = (manifest_v12_path or (root / "data" / "canonical" / "splits_manifest.json")).resolve()

    man_v2 = verify_splits_manifest_seal(m_v2)
    man_v12 = verify_splits_manifest_seal(m_v12)
    tensors_v2 = man_v2.get("tensors", [])

    results: List[Dict[str, Any]] = []

    def _pass(vid: str, name: str, detail: str) -> None:
        results.append({"vector": vid, "name": name, "passed": True, "detail": detail})

    def _fail(vid: str, name: str, detail: str) -> None:
        results.append({"vector": vid, "name": name, "passed": False, "detail": detail})

    # --- V16: Anti-look-ahead MARPOR×ParlGov + cuarentena ESP v2.0 en G2 ---
    try:
        # 16a. resolve_dynamic_bloc_sign rechaza t_manifesto > t_eval
        la_res_blocked = False
        try:
            resolve_dynamic_bloc_sign(
                "GBR",
                1989.92,
                marpor_cab_rile=25.0,
                marpor_manifesto_t=1990.42,
            )
        except LookAheadViolationError:
            la_res_blocked = True

        # 16b. lookup_causal_party_manifesto rechaza manifiesto 1990-06-01 para gabinete 1989-12-01
        la_lu_blocked = False
        fake_lookup = {51320: [(1990.4164, 1990, 22.0, 1.5)]}
        try:
            lookup_causal_party_manifesto(51320, 1989.915, fake_lookup, forbid_future_only_strict=True)
        except LookAheadViolationError:
            la_lu_blocked = True

        # 16c. ESP v2.0 tensor bloqueado en load_for_gate("G2")
        esp_v2_rels = [
            e["relpath"]
            for e in tensors_v2
            if e.get("country_iso3") == "ESP"
            and e.get("tensor_family") in {"EAD_DYAD_APPROVAL_QUARTERLY", "INST_EROSION_ANNUAL", "VPARTY_CABINET_SUPPLY"}
            and str(e["relpath"]).endswith(".npz")
        ]
        esp_blocked = False
        if esp_v2_rels:
            try:
                load_for_gate("G2", root / esp_v2_rels[0], manifest_path=m_v2, project_root=root)
            except QuarantineViolationError:
                esp_blocked = True
        if la_res_blocked and la_lu_blocked and esp_blocked:
            _pass(
                "V16",
                "anti_lookahead_and_esp_v2_quarantine",
                f"LookAheadViolationError en t_manifesto>t_cab + bloqueo G2 de {esp_v2_rels[0]}",
            )
        else:
            _fail(
                "V16",
                "anti_lookahead_and_esp_v2_quarantine",
                f"la_res={la_res_blocked}, la_lu={la_lu_blocked}, esp_blocked={esp_blocked}",
            )
    except Exception as exc:  # noqa: BLE001
        _fail("V16", "anti_lookahead_and_esp_v2_quarantine", f"Excepción inesperada: {exc}")

    # --- V17: Anti-interpolación EAD + anti-concatenación WDI + cuarentena COL v2.0 en G2 ---
    try:
        # 17a. Cero trimestres imputados en EAD_DYAD_APPROVAL_QUARTERLY
        ead_csv = root / "data" / "raw" / "manual" / "EAD 3.0 Quarterly_11282023.csv"
        raw_ead = pd.read_csv(
            ead_csv,
            usecols=["qtr", "Country", "wb_code", "app_marginals_obs", "neg_marginals_obs"],
            low_memory=False,
        )
        imp_keys: set[tuple[str, int, int]] = set()
        for r in raw_ead.itertuples(index=False):
            iso = str(r.wb_code).strip().upper()
            ao = float(r.app_marginals_obs) if pd.notna(r.app_marginals_obs) else 0.0
            no = float(r.neg_marginals_obs) if pd.notna(r.neg_marginals_obs) else 0.0
            q_txt = str(r.qtr).strip().lower()
            if len(q_txt) == 6 and q_txt[4] == "q" and q_txt[:4].isdigit():
                # Solo comprobar los países sin sufijo o sufijos seleccionados
                if (ao <= 0.0 or no <= 0.0) and (
                    ("_" not in str(r.Country))
                    or str(r.Country) in {"France_Pres", "Poland_Exec", "Portugal_Exec", "Czech Republic_Exec", "Finland_Exec"}
                ):
                    imp_keys.add((iso, int(q_txt[:4]), int(q_txt[5])))

        ead_leaked_imputed = 0
        ead_entries = [
            e
            for e in tensors_v2
            if e.get("tensor_family") == "EAD_DYAD_APPROVAL_QUARTERLY"
            and str(e["relpath"]).endswith(".npz")
            and not bool(e.get("allowed_in_gate2", False))
        ]
        for ent in ead_entries:
            iso = str(ent["country_iso3"])
            # Inspección exclusiva de eje temporal t_years (Nivel 1, cero lectura de state_raw)
            with np.load(root / ent["relpath"], allow_pickle=False) as npz:
                t_arr = np.asarray(npz["t_years"], dtype=np.float64)
            for tv in t_arr:
                yr_i = int(np.floor(tv))
                q_i = int(round((tv - yr_i) * 4.0 + 0.5))
                if (iso, yr_i, q_i) in imp_keys:
                    ead_leaked_imputed += 1

        # 17b. Anti-concatenación desempleo WDI (wdi_unemp_ilo_pct 0 no-nulos < 1991 y columna separada de wdi_unemp_nat_pct)
        wdi_pq = root / "data" / "canonical" / "panels" / "wdi_macro_controls_v2_0.parquet"
        wdi_cols_ok = False
        wdi_ilo_pre91_nn = -1
        if wdi_pq.exists():
            df_wdi = pd.read_parquet(wdi_pq, columns=["year_ref", "wdi_unemp_ilo_pct", "wdi_unemp_nat_pct"])
            wdi_cols_ok = {"wdi_unemp_ilo_pct", "wdi_unemp_nat_pct"}.issubset(df_wdi.columns)
            wdi_ilo_pre91_nn = int(df_wdi.loc[df_wdi["year_ref"] < 1991, "wdi_unemp_ilo_pct"].notna().sum())

        # 17c. COL v2.0 tensor bloqueado en load_for_gate("G2")
        col_v2_rels = [
            e["relpath"]
            for e in tensors_v2
            if e.get("country_iso3") == "COL"
            and e.get("tensor_family") in {"COL_ELECTORAL_COMPETITION", "EAD_DYAD_APPROVAL_QUARTERLY", "INST_EROSION_ANNUAL"}
            and str(e["relpath"]).endswith(".npz")
        ]
        col_blocked = False
        if col_v2_rels:
            try:
                load_for_gate("G2", root / col_v2_rels[0], manifest_path=m_v2, project_root=root)
            except QuarantineViolationError:
                col_blocked = True

        if ead_leaked_imputed == 0 and wdi_cols_ok and wdi_ilo_pre91_nn == 0 and col_blocked and len(ead_entries) > 0:
            _pass(
                "V17",
                "ead_anti_interpolation_wdi_no_concat_and_col_quarantine",
                f"0/{len(ead_entries)} tensores EAD con trimestres imputados; WDI ILO <1991 non-null=0; bloqueo G2 de {col_v2_rels[0]}",
            )
        else:
            _fail(
                "V17",
                "ead_anti_interpolation_wdi_no_concat_and_col_quarantine",
                f"ead_imp={ead_leaked_imputed}, wdi_ok={wdi_cols_ok}, ilo_pre91={wdi_ilo_pre91_nn}, col_blocked={col_blocked}",
            )
    except Exception as exc:  # noqa: BLE001
        _fail("V17", "ead_anti_interpolation_wdi_no_concat_and_col_quarantine", f"Excepción: {exc}")

    # --- V18: Anti-Tony-Blair COL 1958–1974 y GBR <= 1944 + cuarentena GBR completo (>= 1996) en G2 ---
    try:
        r_col = resolve_dynamic_bloc_sign("COL", 1966.6, year_ref=1966, marpor_cab_rile=30.0, dpi_execrlc=1.0, vparty_cab_lr=1.5)
        r_gbr = resolve_dynamic_bloc_sign("GBR", 1938.5, year_ref=1938, marpor_cab_rile=35.0, dpi_execrlc=1.0, vparty_cab_lr=1.5)
        col_guard_ok = (r_col.bloc_sign is None) and (r_col.ideology_kind == "none")
        gbr_guard_ok = (r_gbr.bloc_sign is None) and (r_gbr.ideology_kind == "none")

        cab_pq = root / "data" / "canonical" / "panels" / "cabinet_episodes_v2_0.parquet"
        df_cab_meta = pd.read_parquet(
            cab_pq,
            columns=["country_iso3", "start_year", "constitutional_pact_turnover", "cabinet_ideology_bloc_sign"],
        )
        col_fn = df_cab_meta[(df_cab_meta["country_iso3"] == "COL") & (df_cab_meta["start_year"].isin([1962, 1966, 1970]))]
        col_pact_ok = (
            len(col_fn) == 3
            and bool(col_fn["constitutional_pact_turnover"].all())
            and bool(col_fn["cabinet_ideology_bloc_sign"].isna().all())
        )

        gbr_full_rels = [
            e["relpath"]
            for e in tensors_v2
            if e.get("country_iso3") == "GBR"
            and e.get("tensor_family") == "GBR_POLICY_MOOD_ANNUAL"
            and not bool(e.get("allowed_in_gate2", False))
        ]
        gbr_s1_rels = [
            e["relpath"]
            for e in tensors_v2
            if e.get("country_iso3") == "GBR"
            and e.get("tensor_family") == "GBR_POLICY_MOOD_ANNUAL"
            and bool(e.get("allowed_in_gate2", False))
        ]
        gbr_full_blocked = False
        if gbr_full_rels:
            try:
                load_for_gate("G2", root / gbr_full_rels[0], manifest_path=m_v2, project_root=root)
            except QuarantineViolationError:
                gbr_full_blocked = True
        gbr_s1_ok = False
        if gbr_s1_rels:
            ld = load_for_gate("G2", root / gbr_s1_rels[0], manifest_path=m_v2, project_root=root)
            gbr_s1_ok = (len(ld["arrays"]["year_ref"]) == 51) and (int(ld["arrays"]["year_ref"].max()) == 1995)

        if col_guard_ok and gbr_guard_ok and col_pact_ok and gbr_full_blocked and gbr_s1_ok:
            _pass(
                "V18",
                "anti_tony_blair_col_gbr_and_gbr_mood_quarantine",
                "COL 1958–1974 pacto=True & sign=None; GBR<=1944 sign=None; GBR completo bloqueado en G2 y GBR S1_DEV N=51 autorizado",
            )
        else:
            _fail(
                "V18",
                "anti_tony_blair_col_gbr_and_gbr_mood_quarantine",
                f"col_g={col_guard_ok}, gbr_g={gbr_guard_ok}, col_pact={col_pact_ok}, gbr_blk={gbr_full_blocked}, gbr_s1={gbr_s1_ok}",
            )
    except Exception as exc:  # noqa: BLE001
        _fail("V18", "anti_tony_blair_col_gbr_and_gbr_mood_quarantine", f"Excepción: {exc}")

    # --- V19: Paridad homogénea + deterministic_counter + infiltración 1944/1996 en parquets S1_DEV ---
    try:
        # 19a. Verificar metadatos de paridad y guarda deterministic_counter en tensores EAD
        ead_s1_entries = [
            e
            for e in tensors_v2
            if e.get("tensor_family") == "EAD_DYAD_APPROVAL_QUARTERLY"
            and bool(e.get("allowed_in_gate2", False))
            and str(e["relpath"]).endswith(".npz")
        ]
        ead_all_entries = [
            e
            for e in tensors_v2
            if e.get("tensor_family") == "EAD_DYAD_APPROVAL_QUARTERLY"
            and str(e["relpath"]).endswith(".npz")
        ]
        parity_counter_ok = len(ead_all_entries) > 0
        for ent in ead_all_entries:
            with np.load(root / ent["relpath"], allow_pickle=False) as npz:
                meta = json.loads(str(npz["metadata_json"].item()))
                # Verificar solo metadatos + signo >= 0 del contador determinista en S1_DEV
                if meta.get("deterministic_counter") != [False, False, False, True, False]:
                    parity_counter_ok = False
                if meta.get("wsindy_derivative_allowed") != [True, True, True, False, True]:
                    parity_counter_ok = False
                if meta.get("channel_parities") != ["ODD", "EVEN", "ODD", "UNSIGNED_INDEX", "ODD"]:
                    parity_counter_ok = False
                if meta.get("q6_eligible") is not False:
                    parity_counter_ok = False
                if ent in ead_s1_entries:
                    arr_cnt = np.asarray(npz["state_raw"], dtype=np.float64)[:, 3]
                    if bool(np.any(arr_cnt < -1e-9)):
                        parity_counter_ok = False

        # 19b. Infiltración de fila year_ref=1944 y year_ref=1996 en parquets S1_DEV bloqueada en G2
        infil_blocked_all = True
        for pq_rel, bad_yr in (
            ("data/canonical/panels/s1_dev/cabinet_episodes_s1_dev.parquet", 1944),
            ("data/canonical/panels/s1_dev/wdi_macro_s1_dev.parquet", 1996),
        ):
            src_pq = root / pq_rel
            if not src_pq.exists():
                infil_blocked_all = False
                continue
            with tempfile.TemporaryDirectory() as tmpd:
                troot = Path(tmpd)
                dst_pq = troot / pq_rel
                dst_pq.parent.mkdir(parents=True, exist_ok=True)
                df_tmp = pd.read_parquet(src_pq)
                bad_row = df_tmp.iloc[[0]].copy()
                bad_row["year_ref"] = bad_yr
                if "start_year" in bad_row.columns:
                    bad_row["start_year"] = bad_yr
                if "end_year" in bad_row.columns:
                    bad_row["end_year"] = bad_yr
                pd.concat([df_tmp, bad_row], ignore_index=True).to_parquet(dst_pq, index=False)
                rec_pq = {
                    "relpath": pq_rel,
                    "sha256": hashlib.sha256(dst_pq.read_bytes()).hexdigest(),
                    "allowed_in_gate2": True,
                    "gate2_bucket": "s1_dev_v20_ext",
                }
                tman = troot / "data" / "canonical" / "splits_manifest_v2_0.json"
                write_splits_manifest_with_seal(tman, [rec_pq], manifest_version="gate1_splits_v2.0")
                blocked_here = False
                try:
                    load_for_gate("G2", dst_pq, manifest_path=tman, project_root=troot)
                except QuarantineViolationError:
                    blocked_here = True
                if not blocked_here:
                    infil_blocked_all = False

        if parity_counter_ok and infil_blocked_all:
            _pass(
                "V19",
                "parity_deterministic_counter_and_parquet_infiltration",
                f"Paridad homogénea + deterministic_counter verificado en {len(ead_all_entries)} tensores EAD; infiltración 1944/1996 en parquets S1_DEV bloqueada",
            )
        else:
            _fail(
                "V19",
                "parity_deterministic_counter_and_parquet_infiltration",
                f"parity_counter_ok={parity_counter_ok}, infil_blocked_all={infil_blocked_all}",
            )
    except Exception as exc:  # noqa: BLE001
        _fail("V19", "parity_deterministic_counter_and_parquet_infiltration", f"Excepción: {exc}")

    # --- V20: Inmutabilidad bit a bit de los 375/375 .npz de v1.2b ---
    try:
        v12_npz = [e for e in man_v12.get("tensors", []) if str(e["relpath"]).endswith(".npz")]
        checked = 0
        mismatches: List[str] = []
        for ent in v12_npz:
            p = root / ent["relpath"]
            if not p.exists():
                mismatches.append(f"MISSING:{ent['relpath']}")
                continue
            actual_sha = hashlib.sha256(p.read_bytes()).hexdigest()
            if actual_sha != ent["sha256"]:
                mismatches.append(f"SHA_DIFF:{ent['relpath']}")
            checked += 1

        if checked == 375 and not mismatches:
            _pass(
                "V20",
                "v12b_375_npz_bit_for_bit_immutability",
                "375/375 tensores .npz de v1.2b verificados 100% idénticos bit a bit (SHA-256) y splits_manifest.json intacto",
            )
        else:
            _fail(
                "V20",
                "v12b_375_npz_bit_for_bit_immutability",
                f"checked={checked}/375, mismatches={mismatches[:5]}",
            )
    except Exception as exc:  # noqa: BLE001
        _fail("V20", "v12b_375_npz_bit_for_bit_immutability", f"Excepción: {exc}")

    # Ejecutar también la batería base 15/15 contra splits_manifest.json (v1.2b intacto)
    rt_v12 = run_quarantine_red_team_suite(project_root=root, manifest_path=m_v12)

    passed_v2 = sum(1 for r in results if r["passed"])
    total_v2 = len(results)
    verdict = (
        "PASS_ZERO_LEAKS"
        if (passed_v2 == total_v2 == 5 and rt_v12["verdict"] == "PASS_ZERO_LEAKS")
        else "FAIL"
    )
    if verdict != "PASS_ZERO_LEAKS":
        raise AssertionError(f"Fallo Red Team Gate 1 v2.0 ({passed_v2}/{total_v2}): {results}")

    return {
        "verdict": verdict,
        "v16_v20_passed": passed_v2,
        "v16_v20_total": total_v2,
        "baseline_v1_v15_blocked": rt_v12["attacks_blocked"],
        "baseline_v1_v15_total": rt_v12["attacks_run"],
        "combined_passed": passed_v2 + int(rt_v12["attacks_blocked"]),
        "combined_total": total_v2 + int(rt_v12["attacks_run"]),
        "v16_v20_details": results,
    }
