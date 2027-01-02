"""Record or verify an ARM64 archive without loading it into a container runtime."""
import hashlib
import json
from pathlib import Path
import re
import sys
import tarfile


SOURCE = "https://github.com/Las-Pawmas/terminus-source"


def inspect(path, revision, version):
    if not re.fullmatch(r"[0-9a-f]{40}", revision) or not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Invalid Git revision or version")
    release = f"{version}-lp.{revision}"
    with tarfile.open(path, "r:") as archive:
        manifest, = json.load(archive.extractfile("manifest.json"))
        raw = archive.extractfile(manifest["Config"]).read()
        config = json.loads(raw)
        labels = config["config"]["Labels"]
        if labels.get("org.opencontainers.image.source") != SOURCE:
            raise ValueError("Expected the Las Pawmas Terminus repository as image source")
        if (config["os"], config["architecture"]) != ("linux", "arm64"):
            raise ValueError("Expected linux/arm64")
        if (labels["org.opencontainers.image.revision"] != revision
                or labels["org.opencontainers.image.version"] != release):
            raise ValueError("Image identity does not match checkout")
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return {"version": release, "revision": revision, "platform": "linux/arm64",
            "image_id": "sha256:" + hashlib.sha256(raw).hexdigest(),
            "archive_sha256": digest.hexdigest()}


def main(mode, directory, revision, version, *args):
    root = Path(directory)
    record = root / "identity.json"
    data = inspect(root / "terminus.tar", revision, version)
    if mode == "record":
        with record.open("x") as output:
            print(json.dumps(data, indent=2), file=output)
    elif mode == "verify":
        expected, = args
        if data != json.loads(record.read_text()) or data["archive_sha256"] != expected:
            raise ValueError("Archive differs from recorded build")
    else:
        raise ValueError("Expected record or verify")
    print(data["archive_sha256"])


if __name__ == "__main__":
    main(*sys.argv[1:])
