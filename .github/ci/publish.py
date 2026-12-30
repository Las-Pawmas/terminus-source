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


def check_inventory():
    pages = json.loads(subprocess.check_output([
        "gh", "api", "--paginate", "--slurp",
        "orgs/Las-Pawmas/packages?package_type=container&per_page=100"
    ], text=True))
    for page in pages:
        for package in page:
            if package["name"].lower() == "terminus-source":
                check_package(package)


def publish(crane, archive, identity, refs):
    tag = f"{IMAGE}:{identity['version']}"
    crane("validate", "--tarball", str(archive))
    # A network or authorization failure must never mean that the tag is free.
    try:
        crane("digest", tag)
    except subprocess.CalledProcessError as error:
        if not re.search(r"\b(MANIFEST_UNKNOWN|NAME_UNKNOWN)\b", error.stderr or ""):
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
    check_package(api("orgs/Las-Pawmas/packages/container/terminus-source"))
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
    check_inventory()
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
