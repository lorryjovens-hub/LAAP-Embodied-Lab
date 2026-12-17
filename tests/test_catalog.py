import unittest
from laap_embodied.catalog import from_lhp, from_xiaozhi

def tool(name="self.audio_speaker.set_volume"):
    return {"name": name, "inputSchema": {"type": "object", "properties": {
        "volume": {"type": "integer", "minimum": 0, "maximum": 100}}}}

def lhp(tools):
    return {"jsonrpc": "2.0", "method": "device.register", "params": {
        "device_id": "fixture-lhp", "tools": tools}}

def mcp(tools, **extra):
    return {"type": "mcp", "payload": {"jsonrpc": "2.0", "id": 1,
        "result": {"tools": tools, **extra}}}

class CatalogTests(unittest.TestCase):
    def test_lhp_untrusted_candidate(self):
        c = from_lhp(lhp([tool()]))[0]
        self.assertEqual(c.source, "lhp")
        self.assertFalse(c.executable)

    def test_mcp_same_schema(self):
        a = from_lhp(lhp([tool()]))[0]
        b = from_xiaozhi("fixture-mcp", mcp([tool()]), 1)[0]
        self.assertEqual(a.schema_digest, b.schema_digest)
        self.assertFalse(b.executable)

    def test_no_duplicate_names(self):
        with self.assertRaises(ValueError):
            from_lhp(lhp([tool(), tool()]))

    def test_no_partial_catalog(self):
        with self.assertRaises(ValueError):
            from_xiaozhi("fixture", mcp([tool()], nextCursor="next"), 1)

    def test_id_type(self):
        with self.assertRaises(ValueError):
            from_xiaozhi("fixture", mcp([tool()]), True)

    def test_not_action(self):
        p = lhp([tool()])
        p["method"] = "tools.call"
        with self.assertRaises(ValueError):
            from_lhp(p)

    def test_malformed_schema(self):
        t = tool()
        t["inputSchema"] = {"type": "string"}
        with self.assertRaises(ValueError):
            from_lhp(lhp([t]))
