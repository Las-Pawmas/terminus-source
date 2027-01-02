"""Publish the verified archive from the protected Las Pawmas CI job."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

import artifact

REPO = "Las-Pawmas/terminus-source"
IMAGE = "ghcr.io/las-pawmas/terminus-source"
BRANCH = "las-pawmas"
PACKAGE = "orgs/Las-Pawmas/packages/container/terminus-source"


def require_release(env):
    if (env.get("GITHUB_REPOSITORY") != REPO or env.get("GITHUB_EVENT_NAME") != "push"
            or env.get("GITHUB_REF") != f"refs/heads/{BRANCH}"):
        raise ValueError("Expected a Las Pawmas release branch push")


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", path], text=True))


def check_package(package):
    if (package.get("visibility") != "private"
            or (package.get("repository") or {}).get("full_name") != REPO):
        raise ValueError("Expected a private package linked to Las Pawmas")


def registry_missing(error, allowed):
    # Reject mixed errors, authentication failures and generic HTTP 404s.
    message = (error.stderr or "").strip()
    if re.search(r"denied|unauthorized|forbidden|insufficient|\b(?:401|403)\b", message, re.I):
        return False
    codes = re.findall(r"\b[A-Z]+_[A-Z_]+\b", message)
    return len(codes) == 1 and codes[0] in allowed


def check_inventory(crane):
    try:
        package = api(PACKAGE)
    except subprocess.CalledProcessError as error:
        try:
            response = json.loads(error.output or "")
        except ValueError:
            raise error
        if not (isinstance(response, dict) and response.get("message") == "Package not found."
                and str(response.get("status")) == "404"):
            raise

        # GitHub can hide a package behind 404. Require the authenticated
        # registry to report the repository itself absent, even for an empty tag list.
        try:
            crane("ls", IMAGE)
        except subprocess.CalledProcessError as lookup:
            if registry_missing(lookup, {"NAME_UNKNOWN"}):
                return False
            raise RuntimeError("Cannot confirm GHCR package absence") from lookup
        raise RuntimeError("Registry package exists but ownership and visibility are unverified")
    check_package(package)
    return True


def publish(crane, archive, identity, refs):
    tag = f"{IMAGE}:{identity['version']}"
    crane("validate", "--tarball", str(archive))
    exists = check_inventory(crane)
    # If a package appeared since inventory, require a fresh ownership check.
    allowed = {"MANIFEST_UNKNOWN"} if exists else {"NAME_UNKNOWN"}
    try:
        crane("digest", tag)
    except subprocess.CalledProcessError as error:
        if not registry_missing(error, allowed):
            raise RuntimeError("Could not establish registry tag availability") from error
    else:
        raise ValueError("Refusing to replace an existing tag")

    if api(f"repos/{REPO}/git/ref/heads/{BRANCH}")["object"]["sha"] != identity["revision"]:
        raise ValueError("Release branch has advanced since this build")
    crane("push", str(archive), tag, "--image-refs", str(refs))
    digest = crane("digest", tag)
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        raise ValueError("Invalid registry digest")
    pinned = f"{IMAGE}@{digest}"
    if refs.read_text().strip() != pinned:
        raise ValueError("Tag does not match the pushed manifest")
    print(f"Uploaded {pinned}. Checking remote image.")
    check_package(api(PACKAGE))
    manifest = json.loads(crane("manifest", pinned))
    if manifest["config"]["digest"] != identity["image_id"]:
        raise ValueError("Published configuration differs from the candidate")
    # Full validation downloads layers and checks the configuration's diff IDs.
    crane("validate", "--remote", pinned)
    return pinned


def main():
    require_release(os.environ)
    root = Path(os.environ["CANDIDATE"])
    artifact.main("verify", root, os.environ["GITHUB_SHA"], os.environ["TERMINUS_VERSION"],
                  os.environ["EXPECTED_SHA256"])
    identity = json.loads((root / "identity.json").read_text())
    with tempfile.TemporaryDirectory() as auth:
        env = dict(os.environ, DOCKER_CONFIG=auth)
        token = env.pop("GH_TOKEN")
        binary = Path(env["RUNNER_TEMP"]) / "crane"

        def crane(*args, stdin=None):
            return subprocess.run([binary, *args], env=env, input=stdin, capture_output=True,
                                  text=True, check=True).stdout.strip()

        crane("auth", "login", "ghcr.io", "-u", env["GITHUB_ACTOR"], "--password-stdin", stdin=token)
        pinned = publish(crane, root / "terminus.tar", identity, Path(auth) / "refs")
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
        print(f"Verified ARM64 image `{pinned}`", file=summary)


if __name__ == "__main__":
    main()
