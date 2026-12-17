"""Offline LHP and XiaoZhi MCP catalog import. Never dispatches tools."""
from dataclasses import dataclass
import json
from .runtime import digest


@dataclass(frozen=True)
class Candidate:
    source: str
    device_id: str
    name: str
    schema_digest: str
    # A catalog proves neither device identity nor permission.
    executable: bool = False


def _tools(source, device_id, tools):
    if type(device_id) is not str or not device_id or len(device_id) > 128:
        raise ValueError("invalid device id")
    if type(tools) is not list or len(tools) > 256:
        raise ValueError("invalid tool catalog")
    result, seen = [], set()
    for tool in tools:
        if type(tool) is not dict:
            raise ValueError("invalid tool")
        name, schema = tool.get("name"), tool.get("inputSchema")
        if (type(name) is not str or not name or len(name) > 128 or name in seen or
                type(schema) is not dict or schema.get("type") != "object"):
            raise ValueError("invalid or duplicate tool")
        encoded = json.dumps(schema, allow_nan=False)
        if len(encoded.encode()) > 8192:
            raise ValueError("oversized schema")
        seen.add(name)
        result.append(Candidate(source, device_id, name, digest(schema)))
    return tuple(result)


def from_lhp(packet):
    """Parse an offline device.register frame, not a network endpoint."""
    if (type(packet) is not dict or packet.get("jsonrpc") != "2.0" or
            packet.get("method") != "device.register" or type(packet.get("params")) is not dict):
        raise ValueError("expected LHP registration")
    p = packet["params"]
    return _tools("lhp", p.get("device_id"), p.get("tools"))


def from_xiaozhi(device_id, packet, expected_id):
    """Import one complete, non-paginated tools/list reply from an offline fixture.
    Caller supplies correlation ID; this is not a full protocol implementation.
    Reject pagination rather than pretend a partial catalog is complete.
    """
    if type(packet) is not dict or packet.get("type") != "mcp":
        raise ValueError("expected MCP envelope")
    p = packet.get("payload")
    if (type(p) is not dict or p.get("jsonrpc") != "2.0" or "error" in p or
            type(expected_id) not in (int, str) or type(p.get("id")) is not type(expected_id) or
            p["id"] != expected_id or type(p.get("result")) is not dict):
        raise ValueError("invalid MCP response")
    r = p["result"]
    if "nextCursor" in r or r.get("resultType", "complete") != "complete":
        raise ValueError("incomplete catalog")
    return _tools("xiaozhi-mcp", device_id, r.get("tools"))
