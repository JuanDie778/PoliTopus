"""Servidor HTTP local de PoliTopus Diagnostic Studio (`app/server.py`).

Características:
  - 100 % biblioteca estándar (`http.server.ThreadingHTTPServer`), cero dependencias nuevas.
  - Fija hilos BLAS (`OMP/OPENBLAS/MKL/NUMEXPR_NUM_THREADS=1`) antes de importar NumPy/SciPy.
  - Precalienta `get_topology_diagnostics(mode="auto")` y `StudioCatalog` en el hilo principal
    antes de aceptar peticiones concurrentes (`AGENTS.md` §3).
  - Sirve `/` (`app/static/index.html`), `/static/<file>` con protección estricta contra
    path traversal, `GET /api/health`, `GET /api/catalog`, `GET /api/series` y `POST /api/analyze`.
  - Serialización JSON estricta RFC 8259 (`allow_nan=False`) y errores HTTP JSON en español.
"""

from __future__ import annotations

import os

# Fijar presupuesto de hilos BLAS antes de importar NumPy/SciPy (AGENTS.md §3)
for _blas_var in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ.setdefault(_blas_var, "1")

import argparse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import sys
import traceback
from typing import Any, Dict, Mapping, Optional, Tuple
from urllib.parse import parse_qs, unquote, urlparse
import webbrowser

# Garantizar que la raíz del repositorio esté en sys.path cuando se ejecuta `python app/server.py`
_APP_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _APP_DIR.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from app.catalog import StudioCatalog, dumps_strict_json
from app.engine_inspector import StudioInputError, get_bridge_status, run_diagnostic_analysis
from app.physics_b_inspector import get_physics_b_catalog, inspect_physics_b_target
from politopus.engine_bridge import get_topology_diagnostics
from politopus.planes import DerivativeGuardError
from politopus.planes_v2 import ParityMismatchError
from scripts.pilot_physics_b import SandboxFirewallError

STUDIO_VERSION = "1.0.0"
MAX_POST_BODY_BYTES = 2 * 1024 * 1024  # 2 MiB

_STATIC_MIME_OVERRIDES: Dict[str, str] = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".ico": "image/x-icon",
    ".txt": "text/plain; charset=utf-8",
}


class StudioHTTPServer(ThreadingHTTPServer):
    """Subclase de `ThreadingHTTPServer` que conserva catálogo precalentado y rutas estáticas."""

    allow_reuse_address = True
    daemon_threads = True

    def __init__(
        self,
        server_address: Tuple[str, int],
        *,
        catalog: StudioCatalog,
        static_dir: Path,
        bridge_info: Mapping[str, Any],
    ) -> None:
        self.catalog = catalog
        self.static_dir = static_dir.resolve()
        self.bridge_info = dict(bridge_info)
        # Pre-serializar el catálogo inmutable en UTF-8 para respuestas instantáneas
        self.catalog_json_bytes: bytes = dumps_strict_json(catalog.get_catalog_payload()).encode("utf-8")
        super().__init__(server_address, StudioRequestHandler)


class StudioRequestHandler(BaseHTTPRequestHandler):
    """Manejador HTTP para la interfaz estática y la API REST de PoliTopus Studio."""

    protocol_version = "HTTP/1.1"
    server: StudioHTTPServer  # type: ignore[assignment]

    def log_message(self, format: str, *args: Any) -> None:
        sys.stderr.write(f"[studio] {self.address_string()} - {format % args}\n")

    def _send_bytes(
        self,
        status: int,
        body: bytes,
        *,
        content_type: str,
        cache_control: str = "no-store",
    ) -> None:
        try:
            self.send_response(int(status))
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache_control)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def _send_json(self, status: int, payload: Any) -> None:
        raw = dumps_strict_json(payload).encode("utf-8")
        self._send_bytes(status, raw, content_type="application/json; charset=utf-8")

    def _send_error_json(
        self,
        status: int,
        message: str,
        *,
        error_code: str = "ERROR",
        details: Optional[Mapping[str, Any]] = None,
    ) -> None:
        body: Dict[str, Any] = {
            "error": str(message),
            "error_code": str(error_code),
        }
        if details:
            body["details"] = dict(details)
        self._send_json(status, body)

    def _serve_static_file(self, rel_path: str) -> None:
        clean_rel = unquote(rel_path).lstrip("/")
        if not clean_rel or "\\" in clean_rel or "\x00" in clean_rel:
            self._send_error_json(
                HTTPStatus.FORBIDDEN,
                "Ruta estática rechazada por política de seguridad.",
                error_code="INVALID_STATIC_PATH",
            )
            return

        parts = Path(clean_rel).parts
        if any(p in {"..", ".", ""} for p in parts):
            self._send_error_json(
                HTTPStatus.FORBIDDEN,
                "Acceso fuera de app/static/ bloqueado (path traversal).",
                error_code="PATH_TRAVERSAL_BLOCKED",
            )
            return

        static_root = self.server.static_dir
        try:
            target = (static_root / clean_rel).resolve()
        except OSError:
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                "Ruta estática inválida.",
                error_code="INVALID_STATIC_PATH",
            )
            return

        if not target.is_relative_to(static_root):
            self._send_error_json(
                HTTPStatus.FORBIDDEN,
                "Acceso fuera de app/static/ bloqueado.",
                error_code="PATH_TRAVERSAL_BLOCKED",
            )
            return

        if not target.is_file():
            self._send_error_json(
                HTTPStatus.NOT_FOUND,
                f"Archivo estático no encontrado: '{clean_rel}'.",
                error_code="STATIC_NOT_FOUND",
            )
            return

        suffix = target.suffix.lower()
        mime = _STATIC_MIME_OVERRIDES.get(suffix)
        if mime is None:
            guessed, _ = mimetypes.guess_type(str(target))
            mime = guessed or "application/octet-stream"

        data = target.read_bytes()
        self._send_bytes(
            HTTPStatus.OK,
            data,
            content_type=mime,
            cache_control="no-cache",
        )

    def _handle_health(self) -> None:
        bridge = get_bridge_status()
        payload = {
            "status": "ok",
            "service": "politopus-diagnostic-studio",
            "version": STUDIO_VERSION,
            "bridge_mode": bridge["mode_used"],
            "engine_bridge_detail": bridge,
            "total_tensors": int(self.server.catalog.get_catalog_payload().get("total_tensors", 0)),
            "readonly_vault": True,
        }
        self._send_json(HTTPStatus.OK, payload)

    def _handle_catalog(self) -> None:
        self._send_bytes(
            HTTPStatus.OK,
            self.server.catalog_json_bytes,
            content_type="application/json; charset=utf-8",
            cache_control="no-cache",
        )

    def _handle_series(self, query_str: str) -> None:
        qs = parse_qs(query_str, keep_blank_values=False)

        def _first(key: str) -> Optional[str]:
            vals = qs.get(key)
            return vals[0].strip() if vals and vals[0].strip() else None

        oracle_id = _first("oracle_id")
        tensor_id = _first("tensor_id")

        if oracle_id:
            params: Dict[str, Any] = {}
            for k in ("seed", "r_cycles", "zeta", "n_obs", "span_yr", "regime"):
                v = _first(k)
                if v is not None:
                    params[k] = v
            try:
                payload = self.server.catalog.get_oracle_payload(oracle_id, params)
            except KeyError as exc:
                self._send_error_json(
                    HTTPStatus.NOT_FOUND,
                    str(exc),
                    error_code="UNKNOWN_ORACLE_ID",
                )
                return
            except ValueError as exc:
                self._send_error_json(
                    HTTPStatus.BAD_REQUEST,
                    f"Parámetros de oráculo inválidos: {exc}",
                    error_code="INVALID_ORACLE_PARAMS",
                )
                return
            self._send_json(HTTPStatus.OK, payload)
            return

        if tensor_id:
            try:
                payload = self.server.catalog.get_series_payload(tensor_id)
            except KeyError as exc:
                self._send_error_json(
                    HTTPStatus.NOT_FOUND,
                    str(exc),
                    error_code="UNKNOWN_TENSOR_ID",
                )
                return
            except FileNotFoundError as exc:
                self._send_error_json(
                    HTTPStatus.NOT_FOUND,
                    str(exc),
                    error_code="TENSOR_FILE_MISSING",
                )
                return
            self._send_json(HTTPStatus.OK, payload)
            return

        self._send_error_json(
            HTTPStatus.BAD_REQUEST,
            "Debes especificar 'tensor_id' o 'oracle_id' en la consulta GET /api/series.",
            error_code="MISSING_SERIES_SELECTOR",
        )

    def _handle_analyze(self) -> None:
        raw_len = self.headers.get("Content-Length")
        if raw_len is None:
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                "Falta cabecera Content-Length en POST /api/analyze.",
                error_code="MISSING_CONTENT_LENGTH",
            )
            return
        try:
            length = int(raw_len)
        except ValueError:
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                "Content-Length inválido.",
                error_code="INVALID_CONTENT_LENGTH",
            )
            return
        if length <= 0 or length > MAX_POST_BODY_BYTES:
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                f"Cuerpo de solicitud vacío o mayor al límite ({MAX_POST_BODY_BYTES} bytes).",
                error_code="INVALID_BODY_SIZE",
            )
            return

        raw_body = self.rfile.read(length)
        try:
            req_payload = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                f"JSON de entrada malformado en POST /api/analyze: {exc}",
                error_code="INVALID_JSON",
            )
            return

        if not isinstance(req_payload, dict):
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                "El cuerpo de POST /api/analyze debe ser un objeto JSON.",
                error_code="INVALID_JSON_TYPE",
            )
            return

        try:
            result = run_diagnostic_analysis(req_payload, self.server.catalog)
        except StudioInputError as exc:
            self._send_error_json(
                exc.status_code,
                str(exc),
                error_code=exc.error_code,
                details=exc.details,
            )
            return
        except DerivativeGuardError as exc:
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                f"Bloqueo científico §8.1 (DerivativeGuardError): {exc}",
                error_code="DERIVATIVE_GUARD_BLOCKED",
            )
            return
        except ParityMismatchError as exc:
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                f"Bloqueo científico R-G2-V2-5 (ParityMismatchError): {exc}",
                error_code="PARITY_MISMATCH_BLOCKED",
            )
            return
        except (KeyError, FileNotFoundError) as exc:
            self._send_error_json(
                HTTPStatus.NOT_FOUND,
                f"Recurso no encontrado: {exc}",
                error_code="RESOURCE_NOT_FOUND",
            )
            return
        except ValueError as exc:
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                f"Solicitud inválida: {exc}",
                error_code="VALUE_ERROR",
            )
            return
        except Exception as exc:
            traceback.print_exc(file=sys.stderr)
            self._send_error_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                f"Error interno ejecutando el motor PoliTopus: {exc}",
                error_code="INTERNAL_ENGINE_ERROR",
            )
            return

        self._send_json(HTTPStatus.OK, result)

    def _handle_physics_b_catalog(self) -> None:
        self._send_json(HTTPStatus.OK, get_physics_b_catalog())

    def _handle_physics_b_inspect(self, query_str: str) -> None:
        qs = parse_qs(query_str, keep_blank_values=False)
        target_vals = qs.get("target")
        target_id = target_vals[0].strip() if target_vals and target_vals[0].strip() else ""
        if not target_id:
            self._send_error_json(
                HTTPStatus.BAD_REQUEST,
                "Debes especificar 'target' en GET /api/physics-b/inspect (ej. ESP, GBR, NOR, USA o un oráculo).",
                error_code="MISSING_PHYSICS_B_TARGET",
            )
            return

        seed_vals = qs.get("seed")
        seed = 20261130
        if seed_vals and seed_vals[0].strip():
            try:
                seed = int(seed_vals[0].strip())
            except ValueError:
                self._send_error_json(
                    HTTPStatus.BAD_REQUEST,
                    f"Semilla 'seed' inválida: '{seed_vals[0]}'.",
                    error_code="INVALID_SEED",
                )
                return

        try:
            payload = inspect_physics_b_target(
                target_id,
                seed=seed,
                project_root=self.server.catalog.project_root,
            )
        except SandboxFirewallError as exc:
            self._send_error_json(
                HTTPStatus.FORBIDDEN,
                str(exc),
                error_code="SANDBOX_FIREWALL_BLOCKED",
                details={"non_sandbox_files_opened_count": 0, "virgin_44_locked": True},
            )
            return
        except KeyError as exc:
            self._send_error_json(
                HTTPStatus.NOT_FOUND,
                str(exc),
                error_code="UNKNOWN_PHYSICS_B_TARGET",
            )
            return
        except Exception as exc:
            traceback.print_exc(file=sys.stderr)
            self._send_error_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                f"Error interno ejecutando inspector Física B: {exc}",
                error_code="PHYSICS_B_INTERNAL_ERROR",
            )
            return

        self._send_json(HTTPStatus.OK, payload)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            if path == "/" or path == "/index.html":
                self._serve_static_file("index.html")
            elif path.startswith("/static/"):
                self._serve_static_file(path[len("/static/") :])
            elif path == "/api/health":
                self._handle_health()
            elif path == "/api/catalog":
                self._handle_catalog()
            elif path == "/api/series":
                self._handle_series(parsed.query)
            elif path == "/api/physics-b/catalog":
                self._handle_physics_b_catalog()
            elif path == "/api/physics-b/inspect":
                self._handle_physics_b_inspect(parsed.query)
            else:
                self._send_error_json(
                    HTTPStatus.NOT_FOUND,
                    f"Ruta no encontrada: '{path}'.",
                    error_code="NOT_FOUND",
                )
        except Exception as exc:
            traceback.print_exc(file=sys.stderr)
            self._send_error_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                f"Error interno atendiendo GET '{path}': {exc}",
                error_code="INTERNAL_SERVER_ERROR",
            )

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            if path == "/api/analyze":
                self._handle_analyze()
            else:
                self._send_error_json(
                    HTTPStatus.NOT_FOUND,
                    f"Ruta POST no encontrada: '{path}'.",
                    error_code="NOT_FOUND",
                )
        except Exception as exc:
            traceback.print_exc(file=sys.stderr)
            self._send_error_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                f"Error interno atendiendo POST '{path}': {exc}",
                error_code="INTERNAL_SERVER_ERROR",
            )

    def do_HEAD(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path in {"/", "/index.html", "/api/health", "/api/catalog"}:
            self.send_response(HTTPStatus.OK)
            self.end_headers()
        else:
            self.send_response(HTTPStatus.NOT_FOUND)
            self.end_headers()


def create_server(
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    project_root: Optional[Path] = None,
) -> StudioHTTPServer:
    """Precalienta `engine_bridge` + `StudioCatalog` en el hilo principal y construye el servidor."""
    root = (project_root or _PROJECT_ROOT).resolve()
    static_dir = root / "app" / "static"

    # Precalentamiento explícito en hilo principal
    _, bridge_info = get_topology_diagnostics(mode="auto")
    catalog = StudioCatalog(project_root=root)

    return StudioHTTPServer(
        (str(host), int(port)),
        catalog=catalog,
        static_dir=static_dir,
        bridge_info=bridge_info,
    )


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="PoliTopus Diagnostic Studio — Servidor HTTP local read-only."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Dirección local de escucha (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="Puerto TCP local (default: 8765)")
    parser.add_argument(
        "--open",
        action="store_true",
        dest="open_browser",
        help="Abrir automáticamente la interfaz en el navegador predeterminado.",
    )
    args = parser.parse_args(argv)

    server = create_server(host=args.host, port=args.port)
    actual_host, actual_port = server.server_address[:2]
    url = f"http://{actual_host}:{actual_port}/"
    n_tensors = server.catalog.get_catalog_payload().get("total_tensors", 0)
    print(
        f"PoliTopus Diagnostic Studio v{STUDIO_VERSION} listo en {url} "
        f"({n_tensors} tensores canónicos | engine_bridge={server.bridge_info.get('mode_used')})",
        flush=True,
    )
    if args.open_browser:
        webbrowser.open(url)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDeteniendo PoliTopus Diagnostic Studio...", flush=True)
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
