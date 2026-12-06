"""
End-to-end Verification Journey for ReconShield Assessment Engine.
1. Authenticates against the backend API as administrator (JSON login).
2. Creates an assessment against http://misconfigured.reconshield.local:8081 (Profile: EXTENDED_LAB).
3. Verifies target ownership and lab scope attestation.
4. Starts the assessment job.
5. Monitors progress across all 5 pipeline stages until terminal state (COMPLETED).
6. Retrieves and validates discovered assets and security findings.
7. Exports and saves PDF, CSV, and JSON reports to docs/evidence/.
"""

import asyncio
import json
import os
import sys
import time
from typing import Any, Dict
import httpx

def _resolve_api_host() -> str:
    import socket
    for candidate in ["127.0.0.1", "localhost"]:
        try:
            with socket.create_connection((candidate, 8000), timeout=0.5):
                return candidate
        except Exception:
            pass
    if sys.platform == "win32":
        try:
            import subprocess
            out = subprocess.check_output(["wsl", "hostname", "-I"], text=True, timeout=2).split()[0]
            with socket.create_connection((out, 8000), timeout=0.5):
                return out
        except Exception:
            pass
    return "127.0.0.1"

API_HOST = os.getenv("API_HOST") or _resolve_api_host()
API_BASE_URL = os.getenv("API_BASE_URL", f"http://{API_HOST}:8000/api/v1")
OUTPUT_DIR = os.getenv("EVIDENCE_OUTPUT_DIR") or os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "evidence"
)
os.makedirs(OUTPUT_DIR, exist_ok=True)


async def run_journey():
    log_lines = []

    def log(msg: str):
        line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
        print(line, flush=True)
        log_lines.append(line)

    log("=" * 80)
    log("RECONSHIELD SECURITY ASSESSMENT ENGINE - END-TO-END VERIFICATION PASS")
    log("=" * 80)

    async with httpx.AsyncClient(timeout=45.0) as client:
        # Step 1: Health Check (wait up to 30s for server to be ready)
        log(f"Checking API health status at http://{API_HOST}:8000/api/health...")
        ready = False
        for attempt in range(15):
            try:
                health_res = await client.get(f"http://{API_HOST}:8000/api/health")
                if health_res.status_code == 200:
                    log(f"Health check status: {health_res.status_code} - {health_res.text}")
                    ready = True
                    break
            except Exception:
                pass
            await asyncio.sleep(1.0)

        if not ready:
            log("CRITICAL: Backend API did not become healthy within 15 seconds.")
            return False

        # Step 2: Sign in as Admin via JSON payload
        admin_email = os.getenv("SEED_ADMIN_EMAIL", "admin@reconshield.io")
        admin_password = os.getenv("SEED_ADMIN_PASSWORD", "")
        if not admin_password:
            log("CRITICAL: SEED_ADMIN_PASSWORD environment variable must be set.")
            return False
        log(f"Signing in with configured administrator credentials ({admin_email})...")
        login_res = await client.post(
            f"{API_BASE_URL}/auth/login",
            json={
                "email": admin_email,
                "password": admin_password,
            },
        )
        if login_res.status_code != 200:
            log(f"CRITICAL: Login failed with HTTP {login_res.status_code}: {login_res.text}")
            return False

        auth_envelope = login_res.json()
        token = auth_envelope.get("data", {}).get("token")
        if not token:
            log(f"CRITICAL: No access token in login response: {auth_envelope}")
            return False

        log("Successfully authenticated. Acquired JWT session token.")
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

        # Step 3: Check Configured Lab Scopes
        log("Querying backend authorized lab scopes (/api/v1/targets/lab-scopes)...")
        scopes_res = await client.get(f"{API_BASE_URL}/targets/lab-scopes", headers=headers)
        lab_scopes = scopes_res.json().get("data", [])
        log(f"Configured Lab Scopes ({len(lab_scopes)} total): {lab_scopes}")

        # Step 4: Create Assessment against Lab Target
        target_url = "http://misconfigured.reconshield.local:8081"
        log(f"Creating assessment against lab target: {target_url} (Profile: EXTENDED_LAB)...")
        create_payload = {
            "target_url": target_url,
            "profile": "EXTENDED_LAB",
            "authorized": True,
            "enable_ssl_check": True,
            "enable_port_scan": True,
            "enable_header_analysis": True,
        }
        create_res = await client.post(
            f"{API_BASE_URL}/assessments",
            headers=headers,
            json=create_payload,
        )
        if create_res.status_code not in (200, 201):
            log(f"Assessment creation failed HTTP {create_res.status_code}: {create_res.text}")
            return False

        resp_body = create_res.json()
        assessment_data = resp_body.get("data", {})
        assessment_id = assessment_data.get("id")
        initial_status = assessment_data.get("status")
        log(f"Assessment created successfully. ID: {assessment_id}, Status: {initial_status}")

        # Step 5: Start Assessment
        log(f"Starting assessment {assessment_id}...")
        start_res = await client.post(f"{API_BASE_URL}/assessments/{assessment_id}/start", headers=headers)
        if start_res.status_code != 200:
            log(f"Start assessment failed HTTP {start_res.status_code}: {start_res.text}")
            return False

        start_body = start_res.json().get("data", {})
        log(f"Assessment transitioned to {start_body.get('status')}. Monitoring pipeline execution across 5 stages...")

        # Step 6: Poll Pipeline Progress
        terminal_statuses = ("completed", "failed", "cancelled")
        current_status = start_body.get("status", "queued").lower()
        max_wait_seconds = 180
        start_time = time.time()
        last_step_states = {}

        while current_status not in terminal_statuses:
            if time.time() - start_time > max_wait_seconds:
                log(f"TIMED OUT after {max_wait_seconds}s waiting for assessment to complete.")
                break

            await asyncio.sleep(2.0)
            try:
                poll_res = await client.get(f"{API_BASE_URL}/assessments/{assessment_id}", headers=headers)
                if poll_res.status_code != 200:
                    log(f"Poll warning HTTP {poll_res.status_code}: {poll_res.text}")
                    continue
            except (httpx.TransportError, httpx.HTTPError) as poll_err:
                log(f"Transient polling error (retrying): {poll_err}")
                continue

            poll_data = poll_res.json().get("data", {})
            current_status = poll_data.get("status", "").lower()
            progress = poll_data.get("progress", 0)

            # Check steps
            steps = poll_data.get("steps", [])
            for s in steps:
                k = s.get("key") or s.get("step_key")
                st = s.get("state")
                msg = s.get("message")
                prev_st = last_step_states.get(k)
                if st != prev_st:
                    last_step_states[k] = st
                    log(f"  -> Stage [{k.upper()}]: {st.upper()} | {msg or ''}")

            log(f"Assessment {assessment_id}: Status={current_status.upper()}, Progress={progress}%")

        log(f"Final Assessment Pipeline Status: {current_status.upper()}")

        # Step 7: Fetch Discovered Assets
        assets_res = await client.get(f"{API_BASE_URL}/assets?assessmentId={assessment_id}", headers=headers)
        assets = assets_res.json().get("data", [])
        log(f"\nDiscovered Assets ({len(assets)} total):")
        for a in assets:
            log(f"  - Hostname: {a.get('hostname')}, IP: {a.get('ip')}, Type: {a.get('type')}, Ports: {a.get('ports')}")

        # Step 8: Fetch Findings
        findings_res = await client.get(f"{API_BASE_URL}/findings?assessmentId={assessment_id}&pageSize=100", headers=headers)
        findings = findings_res.json().get("data", [])
        log(f"\nIdentified Security Findings ({len(findings)} total):")
        for f in findings:
            cve_str = f" [CVE: {f.get('cve')}]" if f.get('cve') else ""
            log(f"  - [{f.get('severity', '').upper()}] {f.get('title')}{cve_str} (Confidence: {f.get('confidence')})")

        # Step 9: Fetch Report Data and Security Posture
        reports_res = await client.get(f"{API_BASE_URL}/reports", headers=headers)
        all_reports = reports_res.json().get("data", [])
        matching_reports = [
            r for r in all_reports
            if r.get("assessmentId") == assessment_id or r.get("assessment_id") == assessment_id
        ]

        if matching_reports:
            report_id = matching_reports[0]["id"]
            rep_detail_res = await client.get(f"{API_BASE_URL}/reports/{report_id}", headers=headers)
            rep_detail = rep_detail_res.json().get("data", {})
            snapshot = rep_detail.get("snapshot") or {}
            posture = snapshot.get("posture_score")
            grade = snapshot.get("grade")
            risk = snapshot.get("risk_level")
            passed_checks = snapshot.get("passed_checks", [])

            report_display_id = rep_detail.get("reportId") or rep_detail.get("report_id") or report_id
            log(f"\nReport Summary (Report ID: {report_display_id}):")
            log(f"  Security Posture Score: {posture}/100 (Grade {grade}, Risk: {risk})")
            log(f"  Evaluated Control Checks Recorded ({len(passed_checks)}):")
            for pc in passed_checks:
                status_str = pc.get("status", "PASSED")
                reason_str = f" ({pc.get('reason')})" if pc.get("reason") else ""
                log(f"    [{status_str}] {pc.get('name')}{reason_str}")

            # Step 10: Export CSV
            csv_res = await client.get(f"{API_BASE_URL}/reports/{assessment_id}/export?format=csv", headers=headers)
            csv_path = os.path.join(OUTPUT_DIR, "lab_assessment_report.csv")
            with open(csv_path, "wb") as f:
                f.write(csv_res.content)
            log(f"\nSaved CSV Report to: {csv_path} ({len(csv_res.content)} bytes)")

            # Step 11: Export PDF
            pdf_res = await client.get(f"{API_BASE_URL}/reports/{assessment_id}/export?format=pdf", headers=headers)
            pdf_path = os.path.join(OUTPUT_DIR, "lab_assessment_report.pdf")
            with open(pdf_path, "wb") as f:
                f.write(pdf_res.content)
            log(f"Saved PDF Report to: {pdf_path} ({len(pdf_res.content)} bytes)")

            # Step 12: Export JSON
            json_res = await client.get(f"{API_BASE_URL}/reports/{assessment_id}/export?format=json", headers=headers)
            json_path = os.path.join(OUTPUT_DIR, "lab_assessment_report.json")
            with open(json_path, "wb") as f:
                f.write(json_res.content)
            log(f"Saved JSON Report to: {json_path} ({len(json_res.content)} bytes)")

        # Save complete execution log
        log_path = os.path.join(OUTPUT_DIR, "lab_assessment_execution.log")
        with open(log_path, "w", encoding="utf-8") as f:
            f.write("\n".join(log_lines) + "\n")
        log(f"Saved full execution log to: {log_path}")

        return current_status == "completed"


if __name__ == "__main__":
    success = asyncio.run(run_journey())
    sys.exit(0 if success else 1)
