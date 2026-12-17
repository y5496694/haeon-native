"""Aiedue DB API contract tests. No network or real credential access."""

import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cli"))
import appstore as store
from spec import Invalid, file_hash


class StoreService:
    def __init__(self):
        self.other = {"packageName": "other.app", "url": "unchanged"}
        self.catalog = store.encode({"apps": [self.other], "schemaVersion": 1})
        self.shares = [{"id": store.CATALOG_ID, "file_path": store.CATALOG}]
        self.files = {}
        self.writes = []
        self.corrupt = self.race = False

    def open(self, req, timeout):
        assert timeout and req.full_url.startswith(store.BASE + "/")
        path = req.full_url[len(store.BASE) :]
        method = req.get_method()
        if method != "GET":
            self.writes.append(path)
        auth = req.get_header("Authorization")
        if path.startswith("/db-cloud/") or path.endswith("/auth/login"):
            assert auth is None
        else:
            assert auth == "Bearer local-test"
        if path.endswith("/auth/login"):
            assert json.loads(req.data)["email"] == "admin@example.invalid"
            data = store.encode({"user": {"role": "admin"}, "token": "local-test"})
        elif path == "/db-api/cloud/shares?projectId=" + store.PROJECT:
            data = store.encode({"shares": self.shares})
        elif path == "/db-api/cloud/shares":
            payload = json.loads(req.data)
            assert payload["projectId"] == store.PROJECT and not payload["security"]["enabled"]
            item = {"id": "shr_local_" + str(len(self.shares)), "file_path": payload["path"]}
            self.shares.append(item)
            data = store.encode({"share": item})
        elif path in (store.storage(store.CATALOG), store.download(store.CATALOG_ID)):
            if method == "PUT":
                assert req.get_header("If-match") == '"1"'
                self.catalog = req.data
            data = self.catalog
        elif path.startswith("/db-cloud/"):
            item = next(r for r in self.shares if store.download(r["id"]) == path)
            data = self.files[store.storage(item["file_path"])]
            if self.race:
                self.catalog = store.encode({"apps": [self.other, {"packageName": "new"}]})
        else:
            assert path.startswith("/db-api/storage/files/apks/haeon/")
            if method == "PUT":
                assert req.get_header("Content-type") == store.APK
                self.files[path] = req.data.read()
                assert int(req.get_header("Content-length")) == len(self.files[path])
                data = b"{}"
            else:
                data = b"bad" if self.corrupt else self.files[path]
        res = io.BytesIO(data)
        res.headers = {"ETag": '"1"'}
        return res


class AppStore(unittest.TestCase):
    def setUp(self):
        self.db = StoreService()
        d = tempfile.TemporaryDirectory(dir=os.environ.get("HAEON_TEST_DIR"))
        self.addCleanup(d.cleanup)
        self.path = Path(d.name) / "test.apk"
        self.path.write_bytes(b"sample payload")
        self.args = SimpleNamespace(update=False, publish=True, allow_debug=False, dry_run=False)
        self.item = {
            "packageName": "dev.game",
            "versionCode": 1,
            "fileName": "game.apk",
            "description": "",
            "bytes": self.path.stat().st_size,
            "sha256": file_hash(self.path),
            "debug": False,
            "publisher": "haeon-native",
            "signerCertificateSha256": "a" * 64,
        }
        self.enterContext(patch.object(store.urllib.request, "build_opener", return_value=self.db))
        self.enterContext(patch.dict(os.environ, HAEON_AIEDUE_TOKEN="local-test"))

    def send(self):
        return store.upload(self.args, self.path, self.item.copy())

    def test_upload_then_publish_and_update(self):
        self.args.publish = False
        info = self.send()
        self.assertTrue(info["uploaded"])
        self.assertFalse(info["published"])
        self.assertEqual(len(self.db.shares), 1)
        self.args.publish = True
        self.assertTrue(self.send()["published"])
        with self.assertRaises(Invalid):
            self.send()
        self.args.update = True
        with self.assertRaises(Invalid):
            self.send()
        self.item.update(versionCode=2, signerCertificateSha256="b" * 64)
        with self.assertRaises(Invalid):
            self.send()
        self.item.update(signerCertificateSha256="a" * 64)
        result = self.send()
        self.assertEqual(json.loads(self.db.catalog)["apps"], [self.db.other, result["apk"]])
        self.assertEqual(result["apk"]["versionCode"], 2)

    def test_dry_run_and_debug_controls(self):
        self.item["debug"] = True
        with self.assertRaises(Invalid):
            self.send()
        self.args.allow_debug = self.args.dry_run = True
        with patch.object(store, "session", side_effect=AssertionError):
            self.assertFalse(self.send()["uploaded"])
        self.assertEqual(self.db.writes, [])

    def test_abort_on_bad_download_or_concurrent_changes(self):
        self.db.corrupt = True
        with self.assertRaisesRegex(Invalid, "SHA-256"):
            self.send()
        self.assertEqual(len(self.db.shares), 1)
        self.db.corrupt = False
        self.db.race = True
        with self.assertRaises(Invalid):
            self.send()
        self.assertNotIn(store.storage(store.CATALOG), self.db.writes)
        self.assertEqual(json.loads(self.db.catalog)["apps"][-1]["packageName"], "new")

    def test_wrong_project(self):
        self.db.shares = []
        with self.assertRaises(Invalid):
            self.send()
        self.assertFalse(self.db.writes)

    def test_combined_login(self):
        bird = Mock()
        bird.status.return_value = {
            "base_url": store.BASE,
            "logged_in": True,
            "admin_id": "admin@example.invalid",
            "remote_sites": [],
            "deployments": [],
        }
        with (
            patch.object(store.narae, "manager", return_value=bird),
            patch("builtins.input", return_value="admin@example.invalid"),
            patch.object(sys.stdin, "isatty", return_value=True),
            patch.object(store.getpass, "getpass", return_value="dummy"),
            patch.object(store, "login", return_value={}) as login,
        ):
            response = store.narae.account(SimpleNamespace(action="login", appstore=True))
        bird.login.assert_called_once_with("admin@example.invalid", "dummy", base_url=store.BASE)
        login.assert_called_once_with("admin@example.invalid", "dummy")
        self.assertEqual(response["appstore"], store.STORE)
        self.assertNotIn("dummy", json.dumps(response))

    def test_account(self):
        with patch.object(store, "vault") as vault, patch.object(os, "name", "nt"):
            result = store.login("admin@example.invalid", "dummy")
            vault.assert_called_once_with("write", "local-test")
            self.assertNotIn("local-test", json.dumps(result))
        with (
            patch.dict(os.environ, HAEON_AIEDUE_TOKEN=""),
            patch.object(store, "vault", return_value=None),
            self.assertRaises(Invalid),
        ):
            store.session()

    def test_upload_real_signed_apk_if_available(self):
        if not os.environ.get("HAEON_STORE_QA_APK"):
            self.skipTest("Set HAEON_STORE_QA_APK and HAEON_STORE_QA_TOOLS for signed APK test")
        self.args.apk = os.environ["HAEON_STORE_QA_APK"]
        self.args.tools = os.environ["HAEON_STORE_QA_TOOLS"]
        self.args.name = self.args.description = None
        self.args.action = "upload"
        self.args.allow_debug = True
        res = store.command(self.args)
        self.assertTrue(res["published"])
        self.assertEqual(res["apk"]["sha256"], file_hash(Path(self.args.apk)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
