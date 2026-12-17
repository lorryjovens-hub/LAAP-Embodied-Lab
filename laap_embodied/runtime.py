"""Single-coordinator, simulation-only native embodied execution."""
from __future__ import annotations

from dataclasses import dataclass, asdict
import hashlib
import json
import math
import sqlite3
import time
import uuid


def digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


@dataclass(frozen=True)
class Capability:
    name: str
    version: str
    minimum: float
    maximum: float
    unit: str

    def __post_init__(self):
        if (not self.name or not self.version or not self.unit or
                not finite(self.minimum) or not finite(self.maximum) or
                self.minimum >= self.maximum):
            raise ValueError("invalid capability")


@dataclass(frozen=True)
class Body:
    body_id: str
    firmware: str
    capability: Capability

    def __post_init__(self):
        if not self.body_id or not self.firmware:
            raise ValueError("invalid body")


@dataclass(frozen=True)
class Lease:
    body_id: str
    owner: str
    epoch: int
    expires_at: float


@dataclass(frozen=True)
class Action:
    action_id: str
    owner: str
    body_id: str
    capability_digest: str
    epoch: int
    target: float
    expires_at: float
    policy: str = "simulation-v2"


@dataclass(frozen=True)
class Observation:
    body_id: str
    revision: int
    value: float
    received_at: float
    stopped: bool


class SimBody:
    """Deterministic fake actuator. Not a hardware implementation."""
    def __init__(self, body: Body, clock=time.monotonic):
        self.body, self.clock = body, clock
        self.value = body.capability.minimum
        self.revision = self.calls = self.fence = 0
        self.stopped = self.lose_ack = False

    def observe(self):
        return Observation(self.body.body_id, self.revision, self.value,
                           self.clock(), self.stopped)

    def install_fence(self, epoch):
        if epoch <= self.fence:
            raise ValueError("non-increasing fence")
        self.fence = epoch

    def apply(self, action, expected_revision, lease):
        c = self.body.capability
        if (self.stopped or self.revision != expected_revision or
                action.body_id != self.body.body_id or action.epoch != self.fence or
                lease.epoch != self.fence or action.owner != lease.owner or
                lease.body_id != action.body_id or
                self.clock() >= min(lease.expires_at, action.expires_at) or
                action.capability_digest != digest(asdict(self.body)) or
                not finite(action.target) or not c.minimum <= action.target <= c.maximum):
            raise RuntimeError("simulation interlock")
        self.calls += 1
        self.value = action.target
        self.revision += 1
        if self.lose_ack:
            raise TimeoutError("lost acknowledgement after effect")
        return self.observe()


class Ledger:
    """SQLite journal with local integrity checks, not external attestation."""
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, payload TEXT NOT NULL, hash TEXT NOT NULL)")
        self.db.commit()
        self.verify()

    def verify(self):
        previous = "0" * 64
        for expected, (seq, payload, h) in enumerate(self.db.execute(
                "SELECT seq,payload,hash FROM events ORDER BY seq"), 1):
            if seq != expected or digest([seq, previous, json.loads(payload)]) != h:
                raise RuntimeError("ledger integrity failure")
            previous = h

    def append(self, kind, subject, data):
        event = {"kind": kind, "subject": subject, "data": data}
        payload = json.dumps(event, sort_keys=True, separators=(",", ":"), allow_nan=False)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT seq,hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
            seq, previous = (row[0]+1, row[1]) if row else (1, "0"*64)
            self.db.execute("INSERT INTO events VALUES (?,?,?)",
                            (seq, payload, digest([seq, previous, event])))

    def events(self):
        return [json.loads(row[0]) for row in self.db.execute(
            "SELECT payload FROM events ORDER BY seq")]

    def history(self, subject):
        return [e for e in self.events() if e["subject"] == subject and
                e["kind"] in {"proposed", "approved", "dispatch", "unknown",
                              "settled", "rejected", "reconciled"}]

    def close(self):
        self.db.close()


class Kernel:
    """Trusted local API. Only SimBody accepted; one coordinator per ledger."""
    def __init__(self, ledger: Ledger, clock=time.monotonic, max_age=2.0):
        if not finite(max_age) or max_age <= 0:
            raise ValueError("invalid observation age")
        self.ledger, self.clock, self.max_age = ledger, clock, max_age
        self.bodies, self.leases = {}, {}
        self.epochs = {}
        self.boot_id = uuid.uuid4().hex
        latest = {}
        for e in ledger.events():
            if e["kind"] == "lease":
                self.epochs[e["subject"]] = e["data"]["epoch"]
            elif e["kind"] in {"proposed", "approved", "dispatch", "unknown",
                              "settled", "rejected", "reconciled"}:
                latest[e["subject"]] = e["kind"]
        # The previous monotonic clock domain and all its leases are invalid.
        for aid, kind in latest.items():
            if kind == "dispatch":
                ledger.append("unknown", aid, {"reason": "unsettled dispatch on restart"})
            elif kind in {"approved", "proposed"}:
                ledger.append("rejected", aid, {"reason": "restart invalidates intent"})

    def register(self, device):
        if type(device) is not SimBody:
            raise TypeError("simulation drivers only")
        bid = device.body.body_id
        if bid in self.bodies:
            raise ValueError("duplicate body")
        self.bodies[bid] = device

    def quarantined(self, body_id):
        subjects = {}
        for e in self.ledger.events():
            if e["kind"] == "proposed":
                subjects[e["subject"]] = [e["data"]["action"]["body_id"], e["kind"]]
            elif e["subject"] in subjects and e["kind"] in {
                "approved", "dispatch", "unknown", "settled", "rejected", "reconciled"
            }:
                subjects[e["subject"]][1] = e["kind"]
        return any(b == body_id and kind in {"dispatch", "unknown"}
                   for b, kind in subjects.values())

    def acquire(self, body_id, owner, ttl):
        if body_id not in self.bodies or not owner or not finite(ttl) or not 0 < ttl <= 60:
            raise ValueError("invalid lease")
        if self.quarantined(body_id):
            raise ValueError("body quarantined")
        previous = self.leases.get(body_id)
        now = self.clock()
        if previous and previous.expires_at > now:
            raise ValueError("body already leased")
        epoch = self.epochs.get(body_id, 0) + 1
        lease = Lease(body_id, owner, epoch, now + ttl)
        self.ledger.append("lease", body_id, {**asdict(lease), "boot_id": self.boot_id})
        self.epochs[body_id] = epoch
        self.bodies[body_id].install_fence(epoch)
        self.leases[body_id] = lease
        return lease

    def release(self, lease):
        if self.leases.get(lease.body_id) != lease:
            raise ValueError("stale lease")
        self.ledger.append("released", lease.body_id, {"epoch": lease.epoch})
        del self.leases[lease.body_id]
        # Fence the old lease even if its deadline has not arrived.
        self.bodies[lease.body_id].install_fence(lease.epoch + 1)
        self.epochs[lease.body_id] = lease.epoch + 1
        self.ledger.append("lease", lease.body_id, {"epoch": lease.epoch + 1, "revoked": True})

    def validate(self, a):
        d = self.bodies.get(a.body_id)
        lease = self.leases.get(a.body_id)
        now = self.clock()
        if (not a.action_id or not a.owner or not d or not lease or
                a.policy != "simulation-v2" or a.owner != lease.owner or
                type(a.epoch) is not int or a.epoch != lease.epoch or
                not finite(a.expires_at) or not now < a.expires_at <= lease.expires_at or
                a.capability_digest != digest(asdict(d.body)) or self.quarantined(a.body_id)):
            raise ValueError("invalid action authority")
        c = d.body.capability
        if not finite(a.target) or not c.minimum <= a.target <= c.maximum:
            raise ValueError("outside capability envelope")
        return d, lease

    def propose(self, a):
        self.validate(a)
        if self.ledger.history(a.action_id):
            raise ValueError("duplicate action")
        self.ledger.append("proposed", a.action_id,
                           {"action": asdict(a), "digest": digest(asdict(a))})

    def approve(self, a, operator):
        self.validate(a)
        h = self.ledger.history(a.action_id)
        if (not operator or not h or h[-1]["kind"] != "proposed" or
                h[0]["data"]["digest"] != digest(asdict(a))):
            raise ValueError("approval mismatch")
        self.ledger.append("approved", a.action_id,
                           {"operator": operator, "digest": digest(asdict(a))})

    def fresh(self, obs, body_id):
        age = self.clock() - obs.received_at
        return (obs.body_id == body_id and finite(obs.value) and
                type(obs.revision) is int and obs.revision >= 0 and
                finite(age) and 0 <= age <= self.max_age and not obs.stopped)

    def execute(self, a):
        h = self.ledger.history(a.action_id)
        if not h or h[0]["data"]["digest"] != digest(asdict(a)):
            raise ValueError("unknown or changed action")
        last = h[-1]["kind"]
        if last in {"unknown", "settled", "rejected", "reconciled"}:
            return last
        if last != "approved":
            raise ValueError("approval required")
        try:
            d, lease = self.validate(a)
            obs = d.observe()
            if not self.fresh(obs, a.body_id):
                raise ValueError("unsafe observation")
        except Exception as exc:
            self.ledger.append("rejected", a.action_id, {"reason": type(exc).__name__})
            return "rejected"
        self.ledger.append("dispatch", a.action_id, {"before": asdict(obs)})
        try:
            result = d.apply(a, obs.revision, lease)
            if (not self.fresh(result, a.body_id) or result.revision <= obs.revision or
                    not math.isclose(result.value, a.target, rel_tol=0, abs_tol=1e-6)):
                raise RuntimeError("unverified effect")
        except Exception as exc:
            self.ledger.append("unknown", a.action_id, {"reason": type(exc).__name__})
            return "unknown"
        self.ledger.append("settled", a.action_id, {"after": asdict(result)})
        return "settled"

    def reconcile(self, action_id, operator, evidence):
        h = self.ledger.history(action_id)
        if not operator or not evidence or not h or h[-1]["kind"] != "unknown":
            raise ValueError("explicit reconciliation required")
        self.ledger.append("reconciled", action_id,
                           {"operator": operator, "evidence": evidence, "effect": "not asserted"})
