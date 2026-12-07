"""Verify the local dashboard proxy, privacy, review conflicts and body caps."""

import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx


def main():
    client = httpx.Client(base_url="http://127.0.0.1:3001", timeout=90, trust_env=False)
    result = {}
    with client:
        assert client.get("/api/health").json()["status"] == "ok"
        response = client.post("/api/scans", data={"source": "fixture", "repository": "bola-vulnerable"},
                               files={"documents": ("privacy-check.md", b"# Review context\npassword='privacyCanary42'", "text/markdown")})
        response.raise_for_status()
        identifier = response.json()["id"]
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            response = client.get(f"/api/scans/{identifier}")
            scan = response.json()
            assert "privacyCanary42" not in response.text
            if scan["status"] in {"completed", "failed"}:
                break
            time.sleep(0.5)
        assert scan["status"] == "completed", scan.get("error")
        fid = scan["findings"][0]["id"]
        url = f"/api/scans/{identifier}/findings/{fid}"
        payload = {"status": "confirmed", "note": "Concurrent verification; password='noteCanary42'", "expected_review_revision": 0}
        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(lambda _: client.patch(url, json=payload).status_code, range(2)))
        assert sorted(statuses) == [200, 409], statuses
        updated = client.get(f"/api/scans/{identifier}").json()
        assert len(updated["review_history"]) == 1
        assert "noteCanary42" not in json.dumps(updated)
        for format in ("json", "markdown"):
            exported = client.get(f"/api/scans/{identifier}/export", params={"format": format})
            assert exported.status_code == 200
            assert "review_history" in exported.text
            assert "privacyCanary42" not in exported.text and "noteCanary42" not in exported.text
        assert client.delete(f"/api/scans/{identifier}/documents").status_code == 200
        deleted = client.get(f"/api/scans/{identifier}").json()
        assert deleted["documentation"]["deleted"] and not deleted["documentation"]["documents"]
        assert deleted["findings"] == updated["findings"] and deleted["review_history"] == updated["review_history"]
        result.update(scan_id=identifier, review_conflict_statuses=statuses, privacy="passed", context_delete="passed", exports="passed")
        caps = {}
        for base in ("http://127.0.0.1:8001", "http://127.0.0.1:3001"):
            # No content-length: exercise actual streamed byte counting.
            oversized = client.post(base + "/api/scans", content=(b"x" * 64 * 1024 for _ in range(2)),
                                    headers={"Content-Type": "application/json"})
            assert oversized.status_code == 413, (base, oversized.status_code, oversized.text)
            caps[base] = oversized.status_code
        result["streamed_upload_caps"] = caps
    output = Path("artifacts/mvp-fix-live-verification.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
