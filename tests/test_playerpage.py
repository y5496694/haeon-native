"""Active profile page compatibility, replay, ownership and public wire precision."""

import json
import sqlite3
import struct
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from test_network import BASE, cli

sys.path.insert(0, str(BASE / "cli"))
from playerpage import PlayerPage
from replication import PLAYER, Roster, body_snapshot
from spec import Invalid
from storage import Store, inspect_store

UID = "1a" * 12
GUEST = "ff" * 12


def page(ack=5):
    raw = b"".join(
        PLAYER.pack(bytes.fromhex(uid), ack, 1.25, 2, 3, 4, 5, 6, 7, 8, True, 0) for uid in (UID, GUEST)
    )
    raw += struct.pack("<6f", 10, 11, 12, 13, 14, 15)
    roster = Roster(dict(labels=["탑"], regions={UID: {"place": True}}), raw, 2, True, False)
    return PlayerPage(roster, {UID: "private", GUEST: "temporary"}, {UID})


class Pages(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.a = self.root / "primary.db"
        self.b = self.root / "second.db"

    def pair(self, mode="pages"):
        db = Store(self.a, "v", 2, "wal", True, self.b, mode)
        self.addCleanup(db.close)
        return db

    def test_decode_private_data(self):
        data = page()
        other = PlayerPage.decode(data.encode())
        self.assertEqual(other.tracked, {UID})
        self.assertEqual(data.checkpoint(UID), other.checkpoint(UID))
        self.assertEqual(other.checkpoint(GUEST)["spawn"], [13, 14, 15])
        bad = json.loads(data.encode())
        bad[0] = 9
        with self.assertRaises(Invalid):
            PlayerPage.decode(json.dumps(bad))
        bad[0] = 1
        bad[1] = ""
        with self.assertRaises(Invalid):
            PlayerPage.decode(json.dumps(bad))

    def test_dynamic_membership_and_recovery(self):
        db = self.pair()
        for ack in range(1, 11):
            db.commit([(0, {"frame": ack}, page(ack))])
        self.assertEqual(db.metrics()["profile_row_writes"], 1)
        self.assertEqual(db.metrics()["profile_snapshots"], 20)
        db.commit([(0, {"frame": 11}, page(11))], first_only=True)
        db.close()
        restored = self.pair()
        self.assertTrue(restored.repaired)
        self.assertEqual(restored.peer(0, UID)["ack"], 11)
        self.assertEqual(restored.temporary(0, GUEST)["ack"], 11)
        self.assertEqual(restored.peer(0, UID)["inside"], {"place": True})
        self.assertIsNone(restored.peer(0, GUEST))
        empty = PlayerPage(Roster(dict(labels=[], regions={}), b"", 0, True, False), {}, set())
        restored.commit([(0, {"frame": 12}, empty)])
        self.assertEqual(restored.peer(0, UID)["ack"], 11)
        self.assertIsNone(restored.temporary(0, GUEST))
        self.assertTrue(inspect_store(self.a, compare=self.b)["comparison"]["equal"])

    def test_transfer_supersedes_page(self):
        db = self.pair()
        db.commit([(0, {"frame": 15}, page())])
        state = db.peer(0, UID)
        state["at"] = [40, 50, 60]
        db.transfer({UID: state}, dict(source=0, to=1, request="cross", id=UID), "cross-sig")
        db.close()
        restored = self.pair()
        self.assertEqual(restored.peer(1, UID)["at"], [40, 50, 60])
        self.assertIsNone(restored.peer(0, UID))
        restored.materialize()
        self.assertTrue(restored.receipt("cross", "cross-sig")["replayed"])
        self.assertEqual(restored.location(UID), 1)
        self.assertEqual(restored.peer(1, UID)["at"], [40, 50, 60])
        self.assertTrue(inspect_store(self.a, compare=self.b)["comparison"]["equal"])

    def test_backup_and_cli(self):
        db = self.pair()
        db.commit([(0, {"frame": 5}, page())])
        dest = self.root / "unpacked.db"
        result = cli(
            "storage", self.a, "--compare", self.b, "--backup", dest, "--expand-profiles", "--player", UID
        )
        self.assertTrue(result["comparison"]["equal"])
        self.assertEqual(result["page_profiles"], 1)
        self.assertEqual(result["profile"]["storage"], "page")
        self.assertNotIn("_link", result["profile"]["state"])
        self.assertEqual(result["profile"]["state"]["prompt"], "탑")
        copied = inspect_store(dest, player=UID, shard=0)
        self.assertEqual(copied["profile"]["state"], result["profile"]["state"])
        self.assertEqual(copied["profile"]["storage"], "row")
        self.assertEqual(copied["active_pages"], [])
        self.assertEqual(inspect_store(self.a)["page_profiles"], 1)
        with self.assertRaises(Invalid):
            inspect_store(self.a, expand_profiles=True)
        with self.assertRaises(FileExistsError):
            inspect_store(self.a, backup=dest)

    def test_open_in_rows_and_upgrade(self):
        db = self.pair("rows")
        db.commit([(0, {"frame": 1}, {UID: page().checkpoint(UID)}, {})])
        db.close()
        other = self.pair()
        other.commit([(0, {"frame": 9}, page(9))])
        other.close()
        old = self.pair("rows")
        self.assertEqual(old.peer(0, UID)["ack"], 9)
        self.assertEqual(old.temporary(0, GUEST)["ack"], 9)
        self.assertTrue(inspect_store(self.a, compare=self.b)["comparison"]["equal"])
        self.assertFalse(inspect_store(self.a)["active_pages"])

    def test_corrupt_page_reference(self):
        db = self.pair()
        db.commit([(0, {"frame": 1}, page())])
        db.close()
        with closing(sqlite3.connect(self.a)) as db, db:
            db.execute("UPDATE pages SET frame=0")
        with self.assertRaises(Invalid):
            inspect_store(self.a)

    def test_round_only_wire_vectors(self):
        body = dict(at=[1.23456, 1.1, 0], orientation=[0.000026, 0, 0, 0.99995], rot=[1.25024, 0, 0])
        packet = dict(world=dict(frame=2, state=dict(time=0.123456), bodies=dict(hero=body)))
        self.assertIs(body_snapshot(packet, None), packet)
        wire = body_snapshot(packet, 3)["world"]
        self.assertEqual(wire["bodies"]["hero"]["at"], [1.235, 1.1, 0])
        self.assertEqual(wire["bodies"]["hero"]["orientation"], [0, 0, 0, 1])
        self.assertEqual(wire["state"]["time"], 0.123456)
        self.assertEqual(body["at"][0], 1.23456)

    def test_idle_per_connection_bases(self):
        import asyncio

        from gateway import Publisher
        from replication import decode

        pub = Publisher(4)
        for uid in [UID, GUEST]:
            pub.users[uid] = dict(
                joined=True, sync=False, delta=True, grid=True, outbox=asyncio.Queue(maxsize=3)
            )

        def tick(frame, a, b, flag=False):
            raw = b"".join(
                PLAYER.pack(bytes.fromhex(uid), ack, 1, 2, 3, 4, 5, 6, 7, 8, True, 0)
                for uid, ack in [(UID, a), (GUEST, b)]
            )
            roster = Roster(dict(labels=[""], regions={}), raw, 2, False, False)
            packet = dict(
                world=dict(frame=frame, bodies=dict(box=dict(at=[frame, 0, 0])), state=dict(flag=flag))
            )
            pub.publish(packet, roster)
            return {
                uid: decode(c["outbox"].get_nowait())
                for uid, c in pub.users.items()
                if not c["outbox"].empty()
            }

        first = tick(1, 0, 0)
        self.assertNotIn("base", first[GUEST])
        self.assertFalse(tick(2, 0, 0))
        third = tick(3, 1, 0)
        self.assertEqual(set(third), {UID})
        self.assertEqual(third[UID]["base"], 1)
        fourth = tick(4, 1, 1)
        self.assertEqual(set(fourth), {GUEST})
        self.assertEqual(fourth[GUEST]["base"], 1)
        fifth = tick(5, 2, 2)
        self.assertEqual(fifth[UID]["base"], 3)
        self.assertEqual(fifth[GUEST]["base"], 4)
        self.assertEqual(fifth[GUEST]["changed"]["box"]["at"], [5, 0, 0])
        self.assertEqual(len(tick(6, 2, 2, True)), 2)
        for n in range(7, 10):
            self.assertFalse(tick(n, 2, 2, True))
        self.assertEqual(len(tick(10, 2, 2, True)), 2)
        self.assertEqual(pub.idle_skipped, 10)
        # A transfer gets a full baseline even if the old owner used another cadence.
        pub.users[GUEST]["sync"] = False
        self.assertNotIn("base", tick(11, 2, 2, True)[GUEST])

    def test_subscriber_indices(self):
        data = page().roster
        raw = b"".join(data.blocks) + struct.pack("<5H", 2, 0, 1, 1, 1)
        view = Roster(dict(labels=data.labels, regions={}), raw, 2, False, True, {GUEST})
        self.assertEqual(view.visible, {GUEST: (1,)})
        self.assertEqual(view.players(view.visible[GUEST])[GUEST]["ack"], 5)
        with self.assertRaises(Invalid):
            Roster(dict(labels=data.labels, regions={}), raw[:-1], 2, False, True, set())


if __name__ == "__main__":
    unittest.main(verbosity=2)
