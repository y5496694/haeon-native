"""Official store contract. No live sessions or uploads in this suite."""

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cli"))
import appstore as store
from spec import Invalid, file_hash


class Api:
    class Failure(Exception):
        pass

    API = "/domain/api/"
    MIME = "application/vnd.android.package-archive"

    def __init__(self, item):
        self.calls = []
        self.app = {**item, "shareId": "shr_123", "publisher": "tester"}

    def lookup(self, pkg):
        return self.app.copy() if pkg else [self.app]

    def verify(self, row):
        return {"verified": True}

    def request(self, method, path, body=None, headers=None):
        assert headers["Authorization"] == "Bearer ephemeral"
        self.calls.append((method, path))
        if method == "GET":
            assert path == self.API + "appstore/me"
            return {"publisher": "tester"}
        assert path in [self.API + "appstore/" + a for a in ("publish", "check")]
        assert body.read() == b"test package"
        return dict(app=self.app.copy(), published=path.endswith("/publish"))


class TestStore(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "test.apk"
        self.path.write_bytes(b"test package")
        self.item = dict(
            packageName="dev.example.test",
            name="Demo",
            description="Hello",
            sha256=file_hash(self.path),
            versionCode=2,
            bytes=self.path.stat().st_size,
            signerCertificateSha256="a" * 64,
            debug=False,
        )
        self.args = SimpleNamespace(
            action="check",
            apk=str(self.path),
            name="Demo",
            description="Hello",
            confirm=False,
            pack_login=False,
        )
        self.api = Api(self.item)
        self.enterContext(patch.object(store, "client", return_value=self.api))
        self.enterContext(
            patch.object(store, "inspect", return_value=(self.path, self.item))
        )
        self.bird = Mock()
        self.bird._load_auth.return_value = (store.narae.BASE, "ephemeral")
        self.bird.status.return_value = dict(
            logged_in=True, admin_id="dummy", base_url=store.narae.BASE
        )
        self.enterContext(patch.object(store.narae, "manager", return_value=self.bird))

    def test_check_and_publish(self):
        self.assertFalse(store.command(self.args)["published"])
        self.assertEqual(
            self.api.calls,
            [
                ("GET", "/domain/api/appstore/me"),
                ("POST", "/domain/api/appstore/check"),
            ],
        )
        self.args.action = "publish"
        with self.assertRaises(Invalid):
            store.command(self.args)
        self.assertEqual(len(self.api.calls), 2)
        self.args.confirm = True
        result = store.command(self.args)
        self.assertTrue(result["download"]["verified"])
        self.assertEqual(result["app"]["publisher"], "tester")
        self.assertNotIn("ephemeral", str(result))

    def test_role_and_debug(self):
        self.item["debug"] = True
        with self.assertRaises(Invalid):
            store.command(self.args)
        self.item["debug"] = False
        self.bird.status.return_value["logged_in"] = False
        with self.assertRaises(Invalid):
            store.command(self.args)
        self.assertFalse(self.api.calls)

    def test_server_rejection_and_transfer_errors(self):
        self.api.app["sha256"] = "changed"
        with self.assertRaises(Invalid):
            store.command(self.args)
        self.api.request = Mock(side_effect=self.api.Failure("denied"))
        with self.assertRaises(Invalid):
            store.command(self.args)
        self.api.request.assert_called_once()

    def test_readback_failure_never_retries(self):
        self.args.action = "publish"
        self.args.confirm = True
        self.api.lookup = Mock(
            return_value={**self.api.app, "publisher": "someone_else"}
        )
        with self.assertRaisesRegex(Invalid, "show"):
            store.command(self.args)
        self.assertEqual(len(self.api.calls), 2)

    def test_public_catalog_no_auth(self):
        self.args.action = "list"
        self.args.apk = None
        self.assertEqual(len(store.command(self.args)["apps"]), 1)
        self.bird.status.assert_not_called()


if __name__ == "__main__":
    unittest.main()
