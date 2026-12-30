"""Exercise publication policy with a simulated registry and no credentials."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import publish


class PublishTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.refs = Path(tmp.name) / "refs"
        self.identity = {"revision": "a" * 40, "version": "0.90.0-lp." + "a" * 40,
                         "image_id": "sha256:" + "b" * 64}
        self.digest = "sha256:" + "c" * 64
        self.head = self.identity["revision"]
        self.config = self.identity["image_id"]
        self.error = "MANIFEST_UNKNOWN"
        self.calls = []

    def api(self, path):
        if "git/ref/" in path:
            return {"object": {"sha": self.head}}
        return {"visibility": "private", "repository": {"full_name": publish.REPO}}

    def crane(self, *args):
        self.calls.append(args)
        if args[0] == "digest":
            if not self.refs.exists() and self.error:
                raise subprocess.CalledProcessError(1, args, stderr=self.error)
            return self.digest
        if args[0] == "push":
            self.refs.write_text(f"{publish.IMAGE}@{self.digest}")
        if args[0] == "manifest":
            return json.dumps({"config": {"digest": self.config}})

    def run_publish(self):
        with patch.object(publish, "api", self.api), patch("builtins.print"):
            return publish.publish(self.crane, "terminus.tar", self.identity, self.refs)

    def test_only_release_push(self):
        env = dict(GITHUB_EVENT_NAME="push", GITHUB_REF="refs/heads/las-pawmas",
                   GITHUB_REPOSITORY="Las-Pawmas/terminus-source")
        publish.require_release(env)
        for key, value in (("GITHUB_EVENT_NAME", "pull_request"), ("GITHUB_REF", "refs/heads/main"),
                           ("GITHUB_REF", "refs/tags/las-pawmas"), ("GITHUB_REPOSITORY", "other/repo")):
            with self.assertRaises(ValueError):
                publish.require_release({**env, key: value})

    def test_only_private_linked_package(self):
        for package in ({"visibility": "public"}, {"visibility": "private", "repository": None},
                        {"visibility": "private", "repository": {"full_name": "other/project"}}):
            with self.assertRaises(ValueError):
                publish.check_package(package)

    def test_collision_and_ambiguous_errors(self):
        for error in (None, "UNAUTHORIZED", "timeout", "DENIED"):
            self.error = error
            with self.assertRaises((ValueError, RuntimeError)):
                self.run_publish()
        self.assertFalse(self.refs.exists())

    def test_stale_revision(self):
        self.head = "d" * 40
        with self.assertRaises(ValueError):
            self.run_publish()
        self.assertFalse(self.refs.exists())

    def test_config_mismatch(self):
        self.config = "wrong"
        with self.assertRaises(ValueError):
            self.run_publish()

    def test_exact_destination_and_digest(self):
        image = "ghcr.io/las-pawmas/terminus-source"
        pinned = self.run_publish()
        self.assertEqual(pinned, f"{image}@{self.digest}")
        self.assertEqual([cmd[2] for cmd in self.calls if cmd[0] == "push"],
                         [f"{image}:{self.identity['version']}"])
        self.assertEqual(self.calls[-1], ("validate", "--remote", pinned))


if __name__ == "__main__":
    unittest.main()
