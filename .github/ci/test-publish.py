"""Exercise publication policy with a simulated registry and no credentials."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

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

    def test_destination_inventory(self):
        with patch("publish.api", return_value=self.api(publish.PACKAGE)) as lookup:
            publish.check_inventory(self.crane)
            lookup.assert_called_once_with("orgs/Las-Pawmas/packages/container/terminus-source")
            lookup.return_value = {"visibility": "public"}
            with self.assertRaises(ValueError):
                publish.check_inventory(self.crane)

    def missing_package(self):
        body = {"message": "Package not found.", "status": "404"}
        return subprocess.CalledProcessError(1, "gh", output=json.dumps(body))

    def test_masked_404_stops_before_push(self):
        for result in ("", "existing-tag", "DENIED", "UNAUTHORIZED", "MANIFEST_UNKNOWN",
                       "404", "timeout", "403 NAME_UNKNOWN", "NAME_UNKNOWN DENIED"):
            with self.subTest(result=result), patch("publish.api", side_effect=self.missing_package()):
                crane = Mock(return_value=result)
                if result not in ("", "existing-tag"):
                    crane.side_effect = [None, subprocess.CalledProcessError(1, "ls", stderr=result)]
                with self.assertRaises(RuntimeError):
                    publish.publish(crane, "archive", self.identity, self.refs)
                self.assertEqual([c.args[0] for c in crane.call_args_list], ["validate", "ls"])
                crane.assert_called_with("ls", publish.IMAGE)

    def test_ambiguous_api_errors_stop(self):
        for body in ("", "timeout", '{"status":"404","message":"Not Found"}',
                     '{"status":"403","message":"Package not found."}', '{"status":"400"}'):
            error = subprocess.CalledProcessError(1, "gh", output=body)
            with patch("publish.api", side_effect=error), self.assertRaises(subprocess.CalledProcessError):
                publish.check_inventory(self.crane)
        self.assertFalse(self.calls)

    def test_first_upload_requires_consistent_absence(self):
        def registry(*args):
            if args[0] == "ls":
                raise subprocess.CalledProcessError(1, args, stderr="NAME_UNKNOWN")
            return self.crane(*args)

        for error in (None, "MANIFEST_UNKNOWN", "DENIED", "NAME_UNKNOWN UNAUTHORIZED"):
            self.error = error
            with patch("publish.api", side_effect=self.missing_package()), self.assertRaises(
                    (ValueError, RuntimeError)):
                publish.publish(registry, "archive", self.identity, self.refs)
            self.assertFalse(self.refs.exists())

        self.error = "NAME_UNKNOWN"
        responses = [self.missing_package(), {"object": {"sha": self.head}}, self.api(publish.PACKAGE)]
        with patch("publish.api", side_effect=responses), patch("builtins.print"):
            publish.publish(registry, "archive", self.identity, self.refs)
        self.assertEqual(sum(cmd[0] == "push" for cmd in self.calls), 1)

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
