"""Offline, read-only robot telemetry normalization; no driver or dispatch authority."""
from dataclasses import dataclass
import math
from .runtime import digest

@dataclass(frozen=True)
class Sample:
    body_id: str
    source: str
    sequence: int
    received_at: float
    positions: tuple[tuple[str, float], ...]
    unit: str

    @property
    def fingerprint(self):
        return digest([self.body_id, self.source, self.sequence,
                       self.received_at, self.positions, self.unit])

def normalize(body_id, source, sequence, received_at, positions, unit):
    if type(body_id) is not str or not body_id or len(body_id)>128:
        raise ValueError("invalid body")
    if source not in ("ros2", "lerobot", "esp32"):
        raise ValueError("unknown source")
    if type(sequence) is not int or sequence < 0:
        raise ValueError("invalid sequence")
    if type(received_at) not in (int,float) or not math.isfinite(received_at) or received_at < 0:
        raise ValueError("invalid receipt time")
    if unit not in ("rad", "deg", "normalized"):
        raise ValueError("explicit unit required")
    if type(positions) is not dict or not 0 < len(positions) <= 128:
        raise ValueError("invalid positions")
    for key, value in positions.items():
        if type(key) is not str or not key or len(key)>128:
            raise ValueError("invalid joint")
        if type(value) not in (int,float) or not math.isfinite(value):
            raise ValueError("invalid position")
    return Sample(body_id, source, sequence, received_at,
                  tuple(sorted((k,float(v)) for k,v in positions.items())), unit)

def from_ros2(body_id, sequence, received_at, message):
    """Offline sensor_msgs/JointState-shaped fixture; receipt clock is local."""
    names, values = message["name"], message["position"]
    if type(names) is not list or type(values) is not list or len(names)!=len(values):
        raise ValueError("joint shape mismatch")
    if any(type(n) is not str for n in names) or len(set(names))!=len(names):
        raise ValueError("invalid joint names")
    return normalize(body_id,"ros2",sequence,received_at,dict(zip(names,values)),"rad")

def from_lerobot(body_id, sequence, received_at, observation, *, unit):
    """Offline scalar motor observation fixture; caller must declare units."""
    positions = {k[:-4]:v for k,v in observation.items()
                 if isinstance(k,str) and k.endswith(".pos")}
    return normalize(body_id,"lerobot",sequence,received_at,positions,unit)

class ObservationWindow:
    """Local single-reader projection. Not authenticated physical evidence."""
    def __init__(self):
        self.latest = {}

    def accept(self, sample):
        key = (sample.body_id,sample.source)
        old = self.latest.get(key)
        if old and (sample.sequence <= old.sequence or sample.received_at < old.received_at):
            raise ValueError("stale or replayed sample")
        self.latest[key] = sample

    def read(self, body_id, source, *, now, max_age):
        sample = self.latest[(body_id,source)]
        if not math.isfinite(now) or not math.isfinite(max_age) or max_age <= 0 or not 0 <= now-sample.received_at <= max_age:
            raise ValueError("expired observation")
        return sample
