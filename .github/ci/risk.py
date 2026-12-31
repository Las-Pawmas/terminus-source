"""Owner-approved private ARM64 exception. Never renew it from the build date."""
from datetime import date, timedelta
import os
import re

REPOSITORY = "Las-Pawmas/terminus-source"
LIBXML_VERSION = "2.12.7+dfsg+really2.9.14-2.1+deb13u3"
POLICY = "672da614c6f495ad8b004120338ac6381402464891165be1b8f9fce5b2eaa1bb"
START = date(2026, 12, 31)
EXPIRY = START + timedelta(days=30)


def eligible(target, finding):
    return (
        target.get("Class") == "os-pkgs" and target.get("Type") == "debian"
        and finding["VulnerabilityID"] == "CVE-2026-6653"
        and finding.get("PkgName") == "libxml2"
        and finding.get("InstalledVersion") == LIBXML_VERSION
        and finding.get("Status") == "affected"
        and not finding.get("FixedVersion")
    )


def approved(metadata, identity, today):
    # The workflow verifies the archive before scanning and matches the Trivy
    # image ID. The final build stage checks the policy bytes and behavior.
    image = metadata.get("ImageConfig", {})
    config = image.get("config", {})
    paths = [v for v in config.get("Env", []) if v.startswith("MAGICK_CONFIGURE_PATH=")]
    return (
        START <= today < EXPIRY
        and os.environ.get("TERMINUS_EXPOSURE") == "private"
        and os.environ.get("GITHUB_REPOSITORY") == REPOSITORY
        and re.fullmatch(r"[0-9a-f]{40}", identity.get("revision", ""))
        and identity["revision"] == os.environ.get("GITHUB_SHA")
        and re.fullmatch(r"sha256:[0-9a-f]{64}", identity.get("image_id", ""))
        and identity["image_id"] == metadata.get("ImageID")
        and re.fullmatch(r"[0-9a-f]{64}", identity.get("archive_sha256", ""))
        and identity.get("platform") == "linux/arm64"
        and image.get("architecture") == "arm64" and image.get("os") == "linux"
        and paths == ["MAGICK_CONFIGURE_PATH=/etc/terminus/imagemagick"]
        and config.get("Labels", {}).get("io.las-pawmas.imagemagick-policy-sha256") == POLICY
    )
