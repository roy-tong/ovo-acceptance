#!/usr/bin/env python3
"""O-03: renderer discovery only reports what is installed."""
import unittest

from ovo_content import rendering


class RenderDiscoveryTest(unittest.TestCase):
    def test_available_and_missing_renderers_are_explicit(self):
        def which(command):
            return "/usr/local/bin/pandoc" if command == "pandoc" else None
        got = rendering.discover(which=which)
        self.assertEqual("ovo.render-profile/1", got["schema"])
        self.assertEqual(["pandoc"], got["available"])
        self.assertIn("slidev", got["missing"])
        self.assertEqual("docx", got["renderers"]["pandoc"]["output"])
        self.assertIn("不自动安装", got["boundary"])

    def test_no_renderer_means_empty_available(self):
        got = rendering.discover(which=lambda command: None)
        self.assertEqual([], got["available"])
        self.assertEqual(sorted(rendering.RENDERERS), got["missing"])


if __name__ == "__main__":
    unittest.main()
