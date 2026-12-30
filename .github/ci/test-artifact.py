"""Offline checks for the archive passed between CI jobs."""
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

import artifact


class ArtifactTest(unittest.TestCase):
    revision = "a" * 40
    version = "0.90.0"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.archive = self.root / "terminus.tar"
        self.create_image()
        artifact.main("record", self.root, self.revision, self.version)
        self.record = self.root / "identity.json"
        self.digest = json.loads(self.record.read_text())["archive_sha256"]

    def create_image(self, arch="arm64", source="https://github.com/Las-Pawmas/terminus-source"):
        labels = {"org.opencontainers.image.revision": self.revision,
                  "org.opencontainers.image.version": self.version + "-lp." + self.revision}
        if source is not None:
            labels["org.opencontainers.image.source"] = source
        with tarfile.open(self.archive, "w") as tar:
            for name, value in [
                ("manifest.json", [{"Config": "config.json"}]),
                ("config.json", {"os": "linux", "architecture": arch, "config": {"Labels": labels}}),
            ]:
                body = json.dumps(value).encode()
                entry = tarfile.TarInfo(name)
                entry.size = len(body)
                tar.addfile(entry, io.BytesIO(body))

    def verify(self):
        artifact.main("verify", self.root, self.revision, self.version, self.digest)

    def test_round_trip_and_changed_bytes(self):
        self.verify()
        with self.archive.open("ab") as output:
            output.write(b"changed")
        with self.assertRaises(ValueError):
            self.verify()
        self.record.write_text(json.dumps(artifact.inspect(self.archive, self.revision, self.version)))
        with self.assertRaises(ValueError):
            self.verify()

    def test_wrong_revision_or_version(self):
        with self.assertRaises(ValueError):
            artifact.inspect(self.archive, "b" * 40, self.version)
        with self.assertRaises(ValueError):
            artifact.inspect(self.archive, self.revision, "0.91.0")

    def test_missing_or_foreign_source(self):
        for source in (None, "https://github.com/other/project"):
            with self.subTest(source=source):
                self.create_image(source=source)
                with self.assertRaisesRegex(ValueError, "image source"):
                    artifact.inspect(self.archive, self.revision, self.version)

    def test_wrong_architecture(self):
        self.create_image("amd64")
        with self.assertRaises(ValueError):
            artifact.inspect(self.archive, self.revision, self.version)


if __name__ == "__main__":
    unittest.main()
