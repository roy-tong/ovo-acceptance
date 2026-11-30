import contextlib
import io
import json
import unittest

from ovo_content import cli


class ContentCliTest(unittest.TestCase):
    def _run(self, argv):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = cli.main(argv)
        return code, output.getvalue()

    def test_platforms_validate(self):
        code, output = self._run(["platforms", "validate"])
        self.assertEqual(0, code)
        self.assertTrue(json.loads(output)["ok"])

    def test_research_validate(self):
        code, output = self._run(["research", "validate"])
        self.assertEqual(0, code)
        self.assertTrue(json.loads(output)["ok"])

    def test_schema_show(self):
        code, output = self._run(["schema", "show", "ovo.platform-rule/1"])
        self.assertEqual(0, code)
        self.assertEqual("ovo.platform-rule/1", json.loads(output)["$id"])

    def test_platforms_list_reports_the_first_slice(self):
        code, output = self._run(["platforms", "list"])
        self.assertEqual(0, code)
        stats = json.loads(output)
        self.assertEqual(3, stats["platforms"])
        self.assertEqual(45, stats["rules"])


if __name__ == "__main__":
    unittest.main()
