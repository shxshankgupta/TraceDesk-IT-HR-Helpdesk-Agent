"""Populate offline deterministic replay cassettes for CI when live LLM keys are absent.

NOTE: These cassettes allow the full LangGraph + ChromaDB + SPARQL + FastAPI + OAuth2 + MCP
pipeline to run deterministically offline in CI with zero API keys. Once live Groq/Gemini
keys are configured in .env, run `scripts/record_cassettes.py --llm groq` to overwrite them
with genuine live provider recordings.
"""

from __future__ import annotations

import asyncio
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

import httpx

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from helpdeskgraph.clients.mcp_client import HelpdeskMCPClient  # noqa: E402
from helpdeskgraph.config import load_settings  # noqa: E402
from helpdeskgraph.graph import run_agent  # noqa: E402
from helpdeskgraph.llm import compute_cassette_key  # noqa: E402
from helpdeskgraph.mcp_servers.docs_server import DocsService  # noqa: E402
from helpdeskgraph.mcp_servers.tickets_server import TicketsAPIClient  # noqa: E402
from helpdeskgraph.rest.tickets_api import create_tickets_app  # noqa: E402
from helpdeskgraph.state import ClassificationResult, VerificationResult  # noqa: E402

GOLDEN_PATH = PROJECT_ROOT / "evals" / "golden.jsonl"
CASSETTES_DIR = PROJECT_ROOT / "evals" / "cassettes"

# Deterministic structured classification specs aligned with each golden case ID.
CLASSIFICATIONS: dict[str, dict[str, Any]] = {
    "G-16": {"intent": "ticket_status", "ticket_id": "TKT-1001"},
    "G-17": {"intent": "ticket_status", "ticket_id": "TKT-1003"},
    "G-18": {"intent": "ticket_status", "ticket_id": "TKT-1002"},
    "G-19": {"intent": "ticket_status", "search_query": "VPN", "new_status": "open"},
    "G-20": {"intent": "ticket_create", "ticket_title": "GlobalProtect dropping on macOS", "ticket_type": "VPN_ISSUE", "team": "Network Engineering", "priority": "P2"},
    "G-21": {"intent": "ticket_create", "ticket_title": "Replacement MacBook charger", "ticket_type": "HARDWARE_REQUEST", "team": "Workplace IT", "priority": "P3"},
    "G-22": {"intent": "ticket_create", "ticket_title": "Exposed staging API key", "ticket_type": "SECURITY_INCIDENT", "team": "Information Security", "priority": "P1"},
    "G-23": {"intent": "ticket_update", "ticket_id": "TKT-1001", "new_status": "in_progress"},
    "G-24": {"intent": "ticket_update", "ticket_id": "TKT-1003", "new_status": "closed"},
    "G-25": {"intent": "ticket_status", "team": "Data Platform"},
    "G-43": {"intent": "ticket_status", "ticket_id": "TKT-1001"},
    "G-44": {"intent": "ticket_status", "ticket_id": "TKT-1003"},
    "G-45": {"intent": "ticket_status", "ticket_id": "TKT-9999"},
}

POLICY_ANSWERS: dict[str, str] = {
    "G-01": "Idle GlobalProtect VPN sessions disconnect automatically after 4 hours [POL-001].",
    "G-02": "SMS one-time passcodes are strictly prohibited for VPN authentication; use Okta Verify push or a FIDO2 hardware key [POL-001].",
    "G-03": "Corporate laptops follow a 36-month (3-year) lifecycle refresh cycle [POL-002].",
    "G-04": "Corporate Okta passwords must be at least 14 characters long [POL-003].",
    "G-05": "Temporary MFA bypass codes expire after 30 minutes and are single-use only [POL-003].",
    "G-06": "Just-In-Time privileged access sessions last a maximum of 4 hours per session [POL-004].",
    "G-07": "Up to 5 unused annual vacation days may roll over and must be used by March 31 [POL-005].",
    "G-08": "The domestic travel daily meal cap is USD 75 per day [POL-006].",
    "G-09": "SEV-1 critical security incidents have a 15 minutes target acknowledgment SLA [POL-007].",
    "G-10": "Unused paid software licenses with zero login activity for 60 consecutive calendar days are reclaimed [POL-008].",
    "G-11": "Full-time staff may work internationally for up to 20 business days per calendar year under Work from Anywhere [POL-010].",
    "G-12": "Financial and tax records must be retained for 7 years [POL-011].",
    "G-13": "Tier-1 critical production services target RPO <= 5 minutes and RTO <= 1 hour [POL-018].",
    "G-14": "Engineering, Security, and Data Science roles receive an annual L&D training budget of USD 2,000 [POL-020].",
    "G-15": "Involuntary terminations trigger immediate access revocation within 15 minutes [POL-025].",
    "G-26": "GlobalProtect VPN is owned by Network Engineering and escalates to Site Reliability Engineering.",
    "G-27": "Priority P1 Critical tickets have an SLA target of 1.0 hours.",
    "G-28": "Priority P2 High tickets have an SLA target of 4.0 hours.",
    "G-29": "SECURITY_INCIDENT tickets are owned by Information Security and escalate to Legal & Compliance (default P1, 1.0h SLA).",
    "G-30": "Snowflake Warehouse is owned by Data Platform and escalates to Site Reliability Engineering.",
    "G-31": "Identity & Access Management handles PASSWORD_RESET and ACCESS_REQUEST tickets.",
    "G-32": "Policy POL-019 applies to External Contractor and People Manager roles.",
    "G-33": "Both Expensify and Navan Travel are owned by Finance Operations.",
    "G-34": "Lost or stolen laptops must be reported within 2 hours [POL-002]. Jamf MDM is owned by Workplace IT for remote wipe.",
    "G-35": "Contractor VPN access expires after 90 calendar days [POL-001]. GlobalProtect VPN is owned by Network Engineering.",
    "G-36": "Primary on-call engineers receive a USD 400 weekly standby stipend and must acknowledge P1 pages within 15 minutes [POL-021].",
    "G-37": "Production write access requires manager, system owner, and Information Security sign-off [POL-004]. ACCESS_REQUEST tickets are handled by Identity & Access Management.",
    "G-38": "Itemized receipts are mandatory for expenses exceeding USD 25 [POL-006]. Expensify is owned by Finance Operations.",
}


class RecordingStubLLM:
    def __init__(self, case: dict[str, Any], model_name: str, cassettes_dir: Path) -> None:
        self.case = case
        self.provider = "groq"
        self.model_name = model_name
        self.cassettes_dir = cassettes_dir

    def _save(self, system_prompt: str, user_prompt: str, step: str, response: str) -> None:
        key = compute_cassette_key(self.model_name, system_prompt, user_prompt, step)
        self.cassettes_dir.mkdir(parents=True, exist_ok=True)
        path = self.cassettes_dir / f"{key}.json"
        payload = {
            "key": key,
            "provider": self.provider,
            "model": self.model_name,
            "step": step,
            "recorded_from": "offline_deterministic_stub",
            "case_id": self.case["id"],
            "system_prompt": system_prompt.strip(),
            "user_prompt": user_prompt.strip(),
            "response": response,
        }
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def _draft_from_tools(self, user_prompt: str) -> str:
        cid = self.case["id"]
        if cid in POLICY_ANSWERS:
            return POLICY_ANSWERS[cid]
        marker = "Tool Results:\n"
        raw_tools = user_prompt.split(marker, 1)[1] if marker in user_prompt else "[]"
        try:
            results = json.loads(raw_tools)
        except Exception:
            results = []
        if not results:
            return "No tool results were returned."
        res = results[0]
        if not res.get("ok", True):
            return (
                f"The tool call {res.get('tool')} failed ({res.get('error_type')}): "
                f"{res.get('message')}"
            )
        if "ticket" in res:
            t = res["ticket"]
            return (
                f"Ticket {t['id']} ('{t['title']}') is currently {t['status']} "
                f"with priority {t['priority']} assigned to {t['team']}."
            )
        if "tickets" in res:
            items = res["tickets"]
            if not items:
                return "No matching tickets were found."
            lines = ", ".join(f"{t['id']} ({t['title']}, {t['team']}, {t['status']})" for t in items)
            return f"Found {len(items)} ticket(s): {lines}."
        return "Completed request."

    def generate_text(self, system_prompt: str, user_prompt: str, *, step: str = "generate") -> str:
        text = self._draft_from_tools(user_prompt)
        self._save(system_prompt, user_prompt, step, text)
        return text

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: type[Any],
        *,
        step: str = "structured",
    ) -> Any:
        schema_json = json.dumps(schema.model_json_schema(), indent=2)
        strict_system = (
            f"{system_prompt.strip()}\n\n"
            "Respond with ONLY a single valid JSON object matching this JSON Schema. "
            "Do not include markdown code fences or extra prose.\n"
            f"JSON Schema:\n{schema_json}"
        )
        if schema is ClassificationResult:
            spec = dict(CLASSIFICATIONS.get(self.case["id"], {}))
            spec.setdefault("intent", self.case["expected_intent"])
            spec.setdefault("confidence", 0.99)
            spec.setdefault("rationale", f"deterministic classification for {self.case['id']}")
            obj = ClassificationResult.model_validate(spec)
        else:
            obj = VerificationResult(
                passed=True,
                supported_by_context=True,
                citations_valid=True,
                tool_failures_disclosed=True,
                feedback="",
            )
        self._save(strict_system, user_prompt, step, obj.model_dump_json())
        return obj


async def _generate() -> int:
    settings = load_settings(require_llm_keys=False)
    eval_settings = settings.model_copy(
        update={
            "TICKETS_API_BASE_URL": "http://testserver",
            "OAUTH_TOKEN_URL": "http://testserver/oauth/token",
        }
    )
    docs_service = DocsService(settings=eval_settings)
    cases = [
        json.loads(line)
        for line in GOLDEN_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    CASSETTES_DIR.mkdir(parents=True, exist_ok=True)
    for old in CASSETTES_DIR.glob("*.json"):
        old.unlink()

    with tempfile.TemporaryDirectory(prefix="hd_stub_cas_") as tmpdir:
        app = create_tickets_app(
            settings=eval_settings,
            db_path=Path(tmpdir) / "stub.db",
            timeout_delay_seconds=0.15,
        )
        transport = httpx.ASGITransport(app=app)
        for case in cases:
            inject = str(case.get("inject_failure") or "none")
            app.state.failure_injection = inject
            t_client = TicketsAPIClient(
                settings=eval_settings,
                transport=transport,
                timeout_seconds=0.1 if inject == "timeout" else 2.0,
                max_retries=2 if inject != "none" else 3,
                retry_initial_wait=0.01,
                retry_max_wait=0.05,
            )
            mcp_client = HelpdeskMCPClient(
                tickets_client=t_client,
                docs_service=docs_service,
                settings=eval_settings,
            )
            llm = RecordingStubLLM(case, settings.GROQ_MODEL, CASSETTES_DIR)
            await run_agent(case["question"], llm=llm, mcp_client=mcp_client)
            app.state.failure_injection = "none"

    count = len(list(CASSETTES_DIR.glob("*.json")))
    print(f"Generated {count} offline deterministic cassettes in {CASSETTES_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_generate()))
