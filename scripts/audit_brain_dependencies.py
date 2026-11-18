"""Verify locked wheel provenance and query exact versions for known advisories."""

import datetime
import json
from pathlib import Path
from urllib.request import Request, urlopen


def main():
    repo = Path(__file__).resolve().parents[1]
    artifacts = json.loads((repo / "requirements/locks/artifacts-win-amd64-py314.json").read_text())
    records = []
    for item in artifacts["packages"]:
        url = f"https://pypi.org/pypi/{item['name']}/{item['version']}/json"
        with urlopen(url, timeout=30) as response:
            release = json.load(response)
        artifact = next(p for p in release["urls"] if p["filename"] == item["filename"])
        if artifact["digests"]["sha256"] != item["sha256"] or artifact["yanked"]:
            raise ValueError("Digest mismatch or yanked artifact: " + item["filename"])
        records.append({"name": item["name"], "version": item["version"], "metadata_url": url,
                        "artifact_url": artifact["url"], "sha256": item["sha256"], "yanked": False,
                        "pypi_advisories": release.get("vulnerabilities", [])})
    query = {"queries": [{"package": {"name": p["name"], "ecosystem": "PyPI"}, "version": p["version"]}
                         for p in records]}
    request = Request("https://api.osv.dev/v1/querybatch", data=json.dumps(query).encode(),
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=30) as response:
        results = json.load(response)
    for item, findings in zip(records, results["results"], strict=True):
        if findings.get("next_page_token"):
            raise ValueError("Advisory pagination requires manual follow-up")
        item["osv"] = findings
    report = {"checked_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "source": "PyPI exact release metadata and OSV querybatch", "packages": records,
              "osv_response": results}
    (repo / "docs/v4/PHASE_00_6_PACKAGE_AUDIT.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if any(p["pypi_advisories"] or p["osv"].get("vulns") for p in records):
        raise SystemExit("Known advisories found; review the report before acceptance")
    print("All locked wheel hashes match PyPI; no PyPI/OSV advisories returned for eight exact versions.")


if __name__ == "__main__":
    main()
