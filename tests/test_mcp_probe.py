#!/usr/bin/env python3
"""O-02: probe the official MCP SDK without claiming cross-host compatibility."""
import unittest

from ovo_acceptance import mcp_probe


class McpProbeTest(unittest.TestCase):
    def test_probe_returns_a_structured_compatibility_input(self):
        got = mcp_probe.probe()
        self.assertEqual("ovo.mcp-sdk-probe/1", got["schema"])
        self.assertIsInstance(got["installed"], bool)
        self.assertIsInstance(got["features"], list)
        self.assertIn("不声明跨宿主兼容", got["boundary"])


if __name__ == "__main__":
    unittest.main()
