import dataclasses
import tempfile
import unittest
from pathlib import Path
from laap_embodied.runtime import Action, Body, Capability, Kernel, Ledger, SimBody, digest

class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.clock = lambda: self.now
        self.l = Ledger()
        self.k = Kernel(self.l, self.clock)
        self.body = Body("sim", "fw-1", Capability("level", "1", 0, 100, "percent"))
        self.d = SimBody(self.body, self.clock)
        self.k.register(self.d)
        self.lease = self.k.acquire("sim", "owner", 20)
        self.a = Action("a", "owner", "sim", digest(dataclasses.asdict(self.body)), self.lease.epoch, 30, 115)

    def tearDown(self):
        self.l.close()

    def ready(self):
        self.k.propose(self.a)
        self.k.approve(self.a, "operator")

    def test_settle_once(self):
        self.ready()
        self.assertEqual(self.k.execute(self.a), "settled")
        self.assertEqual(self.k.execute(self.a), "settled")
        self.assertEqual(self.d.calls, 1)

    def test_approval_required(self):
        self.k.propose(self.a)
        with self.assertRaises(ValueError):
            self.k.execute(self.a)

    def test_digest_binding(self):
        self.k.propose(self.a)
        with self.assertRaises(ValueError):
            self.k.approve(dataclasses.replace(self.a, target=40), "operator")

    def test_bounds_and_nan(self):
        for value in (101, -1, float("nan"), True):
            with self.assertRaises(ValueError):
                self.k.propose(dataclasses.replace(self.a, target=value))

    def test_lease_conflict(self):
        with self.assertRaises(ValueError):
            self.k.acquire("sim", "other", 10)

    def test_owner_mismatch(self):
        with self.assertRaises(ValueError):
            self.k.propose(dataclasses.replace(self.a, owner="other"))

    def test_expiry(self):
        self.ready()
        self.now = 121
        self.assertEqual(self.k.execute(self.a), "rejected")
        self.assertEqual(self.d.calls, 0)

    def test_release_fence(self):
        self.ready()
        self.k.release(self.lease)
        new = self.k.acquire("sim", "owner", 10)
        self.assertGreater(new.epoch, self.lease.epoch)
        self.assertEqual(self.k.execute(self.a), "rejected")
        self.assertEqual(self.d.calls, 0)

    def test_stale_observation(self):
        self.ready()
        old = self.d.observe()
        self.now += 3
        self.d.observe = lambda: old
        self.assertEqual(self.k.execute(self.a), "rejected")

    def test_stop(self):
        self.ready()
        self.d.stopped = True
        self.assertEqual(self.k.execute(self.a), "rejected")

    def test_race_revision(self):
        self.ready()
        apply = self.d.apply
        def race(a, revision, lease):
            self.d.revision += 1
            return apply(a, revision, lease)
        self.d.apply = race
        self.assertEqual(self.k.execute(self.a), "unknown")
        self.assertEqual(self.d.calls, 0)

    def test_lost_ack_quarantine(self):
        self.ready()
        self.d.lose_ack = True
        self.assertEqual(self.k.execute(self.a), "unknown")
        self.assertEqual(self.k.execute(self.a), "unknown")
        self.assertEqual(self.d.calls, 1)
        self.assertTrue(self.k.quarantined("sim"))
        self.now = 121
        with self.assertRaises(ValueError):
            self.k.acquire("sim", "owner", 10)
        self.k.reconcile("a", "operator", "simulator inspected")
        self.assertFalse(self.k.quarantined("sim"))

    def test_manifest_binding(self):
        with self.assertRaises(ValueError):
            self.k.propose(dataclasses.replace(self.a, capability_digest="wrong"))

    def test_integrity(self):
        self.ready()
        self.l.db.execute("UPDATE events SET payload='{}' WHERE seq=1")
        self.l.db.commit()
        with self.assertRaises(RuntimeError):
            self.l.verify()

    def test_restart_pending(self):
        self.ready()
        self.l.append("dispatch", "a", {})
        k = Kernel(self.l, self.clock)
        k.register(SimBody(self.body, self.clock))
        self.assertTrue(k.quarantined("sim"))
        self.assertEqual(k.execute(self.a), "unknown")

    def test_restart_approved(self):
        self.ready()
        k = Kernel(self.l, self.clock)
        k.register(SimBody(self.body, self.clock))
        new = k.acquire("sim", "owner", 10)
        self.assertGreater(new.epoch, self.lease.epoch)
        self.assertEqual(k.execute(self.a), "rejected")

    def test_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"ledger.db"
            l = Ledger(p)
            l.append("example", "id", {"value": 1})
            l.close()
            l = Ledger(p)
            self.assertEqual(l.events()[0]["data"]["value"], 1)
            l.verify()
            l.close()

    def test_real_driver_refused(self):
        with self.assertRaises(TypeError):
            self.k.register(object())

if __name__ == "__main__":
    unittest.main()
