"""Read-only reconciliation under the existing C2 writer lock."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from scripts.weekly_cycle import select_cycle_release
from scripts import verify_c2_business_success as business
from scripts.validate_current_c2_receipt import validate_current_receipt

C1 = "FredericP555/carburantscorse1"
C2 = "FredericP555/carburantscorse2"
TAG = re.compile(r"a4c-v2-shared-\d{8}T\d{6}Z-[1-9]\d*")


def gh(*args):
    return subprocess.check_output(["gh", *args], timeout=60)


def select_release(releases, today, force=False):
    if not force:
        return select_cycle_release(releases, today)
    valid = [r for r in releases if TAG.fullmatch(str(r.get("tagName", "")))
             and r.get("isDraft") is False and r.get("isPrerelease") is False
             and r.get("publishedAt")]
    return max(valid, key=lambda r: r["publishedAt"])["tagName"] if valid else ""


def release_digest(detail, tag):
    if (detail.get("tag_name") != tag or detail.get("draft") is not False
            or detail.get("prerelease") is not False or not detail.get("published_at")):
        raise ValueError("Selected C1 release is not a published production release")
    assets = [a for a in detail.get("assets", []) if a.get("name") == "official_13_20.csv.gz"]
    if len(assets) != 1:
        raise ValueError("C1 release snapshot missing or ambiguous")
    return business._hex_digest(assets[0].get("digest"), "C1 release snapshot")


def local_matches(data, summary, tag, digest):
    try:
        d = business._data_contract(data, "current C2 data")
        s = business._summary_contract(summary, "current C2 summary")
        return d == s and d["c1_release_tag"] == tag and d["c1_snapshot_sha256"] == digest
    except (ValueError, KeyError, TypeError, business.BusinessSuccessError):
        return False


def decide(tag, digest, data, summary, pages=None, receipts=(), active_verify=False, force=False):
    if not tag:
        return "none", False, "no C1 release in current cycle"
    if force or not local_matches(data, summary, tag, digest):
        return "full-update", False, "new or inconsistent C1 provenance" if not force else "explicit manual rebuild"
    if pages is not None:
        for receipt in receipts:
            try:
                if receipt.get("c1_release_bundle_sha256") != digest:
                    continue
                validate_current_receipt(receipt, expected_tag=tag, current_data=data,
                                         current_summary=summary, pages_data=pages[0], pages_summary=pages[1])
                return "none", False, "current C2 repository and Pages proven by business receipt"
            except (ValueError, KeyError, TypeError):
                continue
    if active_verify:
        return "wait", False, "current content; business verifier already active"
    rebuild = pages is None or pages != (data, summary)
    return "repair-publication", rebuild, "current C2 content; only publication proof needs recovery"


def inspect(root, today, force=False):
    releases = json.loads(gh("release", "list", "--repo", C1, "--limit", "50",
                             "--json", "tagName,publishedAt,isDraft,isPrerelease"))
    tag = select_release(releases, today, force)
    if not tag:
        if force:
            raise ValueError("No valid C1 release for explicit rebuild")
        return tag, ("none", False, "no C1 release in current cycle")
    digest = release_digest(json.loads(gh("api", f"repos/{C1}/releases/tags/{tag}")), tag)
    data, summary = (root/"data.json").read_bytes(), (root/"homepage-summary.json").read_bytes()
    if force or not local_matches(data, summary, tag, digest):
        return tag, decide(tag,digest,data,summary,force=force)
    runs = json.loads(gh("run", "list", "--repo", C2, "--workflow", "verify-c2-publication.yml",
                         "--branch", "main", "--limit", "20", "--json", "databaseId,status,conclusion"))
    active = any(r.get("status") != "completed" for r in runs)
    stamp = int(time.time()*1000)
    try:
        pages = business.fetch_pair(business._cache_bust(business.DEFAULT_DATA_URL, stamp),
                                    business._cache_bust(business.DEFAULT_SUMMARY_URL, stamp))
    except Exception as exc:
        print("Pages proof unavailable:", type(exc).__name__)
        pages = None
    receipts = []
    if pages == (data, summary):
        for run in runs:
            if run.get("status") != "completed" or run.get("conclusion") != "success":
                continue
            with tempfile.TemporaryDirectory() as folder:
                try:
                    gh("run", "download", str(run["databaseId"]), "--repo", C2,
                       "--name", "c2-business-success-receipt", "--dir", folder)
                    receipts.append(json.loads((Path(folder)/"c2-business-success.json").read_text()))
                except (OSError, ValueError, subprocess.SubprocessError):
                    continue
                decision = decide(tag,digest,data,summary,pages,receipts,active)
                if decision[0] == "none":
                    return tag, decision
    return tag, decide(tag,digest,data,summary,pages,receipts,active)


def main():
    tag, (action, rebuild, reason) = inspect(Path.cwd(), datetime.now(ZoneInfo("Europe/Paris")).date(),
                                              os.environ.get("FORCE_REBUILD") == "true")
    print("C2 reconciliation:", json.dumps(dict(release_tag=tag,action=action,rebuild_pages=rebuild,reason=reason)))
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            out.write(f"run={'true' if action == 'full-update' else 'false'}\n")
            out.write(f"action={action}\nrelease_tag={tag}\nrebuild_pages={'true' if rebuild else 'false'}\n")

if __name__ == "__main__":
    main()
