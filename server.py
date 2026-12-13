"""
NephroShield & ShiftPass v3.0 — Full-Stack HTTP API Server & Static Application Host.
Supports HL7 FHIR R4 Bundle Export (/api/fhir/<patient_id>), Multilingual Patient Handouts,
Kinetic eGFR, 2021 CKD-EPI Creatinine-Cystatin C, and RRT/CRRT Dosing.
"""

from __future__ import annotations
import argparse
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse

from db import NephroGuardDB
from engine import FORMULARY, evaluate_full_patient_case


class NephroGuardHandler(BaseHTTPRequestHandler):
    db: NephroGuardDB = None  # type: ignore
    ui_html_path: str = ""

    def _send_json(self, status: int, payload: object) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:
        self._send_json(200, {"status": "ok"})

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path in ("/", "/index.html"):
            if os.path.exists(self.ui_html_path):
                with open(self.ui_html_path, "rb") as f:
                    content = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
                return
            self._send_json(200, {"service": "NephroShield & ShiftPass v3.0 API", "status": "online"})
            return

        if path == "/api/health":
            self._send_json(
                200,
                {
                    "status": "healthy",
                    "version": "3.0.0",
                    "service": "NephroShield & ShiftPass Clinical Engine",
                    "formulary_count": len(FORMULARY),
                    "patients_count": len(self.db.list_patients()),
                },
            )
            return

        if path == "/api/formulary":
            self._send_json(200, {"formulary": list(FORMULARY.values())})
            return

        if path == "/api/patients":
            patients = self.db.list_patients()
            evaluated = [
                {
                    "patient_record": p,
                    "evaluation": evaluate_full_patient_case(p),
                }
                for p in patients
            ]
            self._send_json(200, {"patients": evaluated})
            return

        if path.startswith("/api/patients/"):
            pid = path.split("/api/patients/", 1)[1].strip("/")
            p = self.db.get_patient(pid)
            if not p:
                self._send_json(404, {"error": f"Patient '{pid}' not found"})
                return
            self._send_json(200, {"patient_record": p, "evaluation": evaluate_full_patient_case(p)})
            return

        if path.startswith("/api/fhir/"):
            pid = path.split("/api/fhir/", 1)[1].strip("/")
            p = self.db.get_patient(pid)
            if not p:
                self._send_json(404, {"error": f"Patient '{pid}' not found"})
                return
            ev = evaluate_full_patient_case(p)
            self._send_json(200, ev["fhir_bundle"])
            return

        if path == "/api/handoffs":
            self._send_json(200, {"handoff_logs": self.db.list_handoff_logs()})
            return

        self._send_json(404, {"error": f"Unknown endpoint: {path}"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
        try:
            payload = json.loads(raw) if raw else {}
        except json.JSONDecodeError as exc:
            self._send_json(400, {"error": f"Malformed JSON payload: {exc}"})
            return

        try:
            if path == "/api/evaluate":
                result = evaluate_full_patient_case(payload)
                self._send_json(200, result)
                return

            if path == "/api/patients":
                eval_res = evaluate_full_patient_case(payload)
                saved = self.db.upsert_patient(payload)
                self._send_json(201, {"patient_record": saved, "evaluation": eval_res})
                return

            if path == "/api/handoffs":
                eval_res = evaluate_full_patient_case(payload)
                log_entry = self.db.log_handoff(
                    patient_id=str(payload.get("id", "custom")),
                    patient_name=str(payload.get("name", "Patient")),
                    illness_severity=eval_res["ipass"]["illness_severity"],
                    safety_score=eval_res["safety_score"],
                    handoff_markdown=eval_res["ipass"]["markdown"],
                    signed_by=str(payload.get("signed_by", "Clinical Pharmacist")),
                )
                self._send_json(201, {"handoff_log": log_entry, "ipass": eval_res["ipass"]})
                return

            self._send_json(404, {"error": f"Unknown POST endpoint: {path}"})
        except (KeyError, ValueError, TypeError) as exc:
            self._send_json(422, {"error": str(exc)})

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        if path.startswith("/api/patients/"):
            pid = path.split("/api/patients/", 1)[1].strip("/")
            deleted = self.db.delete_patient(pid)
            if not deleted:
                self._send_json(404, {"error": f"Patient '{pid}' not found"})
                return
            self._send_json(200, {"deleted": pid})
            return
        self._send_json(404, {"error": f"Unknown DELETE endpoint: {path}"})

    def log_message(self, fmt: str, *args: object) -> None:
        sys.stderr.write(f"[NephroGuard v3.0 HTTP] {self.address_string()} - {fmt % args}\n")


def run_server(host: str = "127.0.0.1", port: int = 8765, db_path: Optional[str] = None, ui_html: str = "") -> None:
    NephroGuardHandler.db = NephroGuardDB(db_path=db_path)
    NephroGuardHandler.ui_html_path = ui_html
    server = HTTPServer((host, port), NephroGuardHandler)
    print(f"NephroShield & ShiftPass v3.0 server listening on http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NephroShield & ShiftPass v3.0 Full-Stack Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", default=None)
    parser.add_argument("--ui", default="nephroguard_app.html")
    args = parser.parse_args()
    run_server(host=args.host, port=args.port, db_path=args.db, ui_html=args.ui)
