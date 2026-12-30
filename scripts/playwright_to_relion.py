#!/usr/bin/env python3
"""Convert Playwright's native JSON report to RELION's common JSON envelope."""
import json
import os
from datetime import datetime, timezone

source = os.getenv("PLAYWRIGHT_JSON_OUTPUT_NAME", "test-results/playwright-raw.json")
with open(source, encoding="utf-8") as handle:
    raw = json.load(handle)

tests = []
def walk_suite(suite, parent=""):
    title = suite.get("title", "")
    full = " / ".join(part for part in (parent, title) if part)
    for spec in suite.get("specs", []):
        spec_title = " / ".join(part for part in (full, spec.get("title", "")) if part)
        for test in spec.get("tests", []):
            results = test.get("results", [])
            latest = results[-1] if results else {}
            status = latest.get("status", test.get("status", "unknown"))
            if status in ("expected", "passed"):
                normalized = "passed"
            elif status in ("skipped", "interrupted"):
                normalized = "skipped" if status == "skipped" else "failed"
            else:
                normalized = "failed"
            error = latest.get("error") or {}
            tests.append({
                "name": spec_title,
                "suite": full,
                "project": test.get("projectName"),
                "status": normalized,
                "duration_seconds": float(latest.get("duration", 0)) / 1000,
                "failure_message": error.get("message"),
                "failure_detail": error.get("stack"),
                "attachments": [
                    {"name": a.get("name"), "content_type": a.get("contentType"), "path": a.get("path")}
                    for a in latest.get("attachments", [])
                ],
                "retry": latest.get("retry", 0)
            })
    for child in suite.get("suites", []):
        walk_suite(child, full)

for suite in raw.get("suites", []):
    walk_suite(suite)

summary = {"total": len(tests), "passed": 0, "failed": 0, "skipped": 0}
for test in tests:
    summary[test["status"]] = summary.get(test["status"], 0) + 1

payload = {
    "schema_version": "1.0",
    "project": os.getenv("GITHUB_REPOSITORY", "local"),
    "framework": "playwright",
    "execution_id": os.getenv("GITHUB_RUN_ID", "local-" + datetime.now(timezone.utc).isoformat()),
    "run_attempt": int(os.getenv("GITHUB_RUN_ATTEMPT", "1")),
    "branch": os.getenv("GITHUB_REF_NAME", "local"),
    "commit": os.getenv("GITHUB_SHA", ""),
    "run_url": os.getenv("GITHUB_SERVER_URL", "") + "/" + os.getenv("GITHUB_REPOSITORY", "") + "/actions/runs/" + os.getenv("GITHUB_RUN_ID", ""),
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "summary": summary,
    "tests": tests,
    "raw_report_file": source
}
os.makedirs("test-results", exist_ok=True)
with open("test-results/relion-results.json", "w", encoding="utf-8") as handle:
    json.dump(payload, handle, indent=2)
print(f"Wrote RELION report: {summary}")
