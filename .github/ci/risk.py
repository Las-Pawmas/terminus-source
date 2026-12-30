"""Read a narrowly scoped owner decision without changing the source revision."""
from datetime import date, timedelta
import json
import os
import re
import subprocess

REPOSITORY = "Las-Pawmas/terminus-source"
OWNER_ID = 217387936
LIBXML_VERSION = "2.12.7+dfsg+really2.9.14-2.1+deb13u3"


def request_text(identity):
    if (identity["platform"] != "linux/arm64"
            or not re.fullmatch(r"[0-9a-f]{40}", identity["revision"])
            or not re.fullmatch(r"sha256:[0-9a-f]{64}", identity["image_id"])
            or not re.fullmatch(r"[0-9a-f]{64}", identity["archive_sha256"])):
        raise ValueError("Invalid candidate identity")
    return (f"accept private linux/arm64 CVE-2026-6653 debian/libxml2@{LIBXML_VERSION} "
            f"revision={identity['revision']} image={identity['image_id']} "
            f"archive={identity['archive_sha256']} until=")


def decision(comments, commit, identity, today):
    prefix = request_text(identity)
    approvals = []
    for comment in comments:
        if ((comment.get("user") or {}).get("id") != OWNER_ID
                or comment.get("commit_id") != commit or comment.get("path") is not None
                or comment["updated_at"] != comment["created_at"]):
            continue
        body = comment["body"].strip()
        if not body.startswith(prefix):
            continue
        expiry = date.fromisoformat(body[len(prefix):])
        created = date.fromisoformat(comment["created_at"][:10])
        if body == prefix + expiry.isoformat() and created <= today < expiry <= created + timedelta(days=30):
            approvals.append((expiry, comment["id"]))
    # Duplicates must be resolved by the owner, never pick the longer interval.
    return approvals[0] if len(approvals) == 1 else None


def review(identity, today):
    commit = os.environ["RISK_COMMIT"]
    if (os.environ["GITHUB_REPOSITORY"] != REPOSITORY
            or identity["revision"] != os.environ["GITHUB_SHA"]
            or not re.fullmatch(r"[0-9a-f]{40}", commit)):
        raise ValueError("Candidate does not match this workflow")
    pages = json.loads(subprocess.check_output([
        "gh", "api", "--paginate", "--slurp",
        f"repos/{REPOSITORY}/commits/{commit}/comments?per_page=100"
    ], text=True))
    approval = decision((item for page in pages for item in page), commit, identity, today)
    url = f"https://github.com/{REPOSITORY}/commit/{commit}"
    if approval:
        expiry, comment_id = approval
        notice = f"Owner decision [#{comment_id}]({url}#commitcomment-{comment_id}), expires {expiry} UTC."
    else:
        notice = (f"No active acceptance. Review the [commit]({url}) and the scan before deciding. "
                  "For private use only, replace YYYY-MM-DD with the exclusive UTC expiry.\n\n"
                  f"    {request_text(identity)}YYYY-MM-DD")
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as output:
        print(notice, file=output)
    return approval
