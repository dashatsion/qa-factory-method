import sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from checks import quote_check, unique_match
from registry import route


class QuoteCheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        src = Path(self.tmp.name) / "app"
        src.mkdir()
        (src / "labels.js").write_text("export const tip = 'Move this meeting to your calendar app';\n")
        self.roots = [src]

    def tearDown(self):
        self.tmp.cleanup()

    def test_real_text_is_found(self):
        after = 'Hover the icon: the tooltip reads "Move this meeting to your calendar app".'
        self.assertTrue(quote_check.check("", after, self.roots)[0]["found"])

    def test_made_up_text_is_reported_with_the_closest_real_one(self):
        after = 'Hover the icon: the tooltip reads "Move this meeting to your calendar".'
        r = quote_check.check("", after, self.roots)[0]
        self.assertFalse(r["found"])
        self.assertEqual(r["closest"], "Move this meeting to your calendar app")

    def test_text_already_in_the_case_is_not_new(self):
        text = 'The tooltip reads "Some older wording here".'
        self.assertEqual(quote_check.check(text, text, self.roots), [])


class UniqueMatchTest(unittest.TestCase):
    def test_one_match_applies(self):
        self.assertEqual(unique_match.apply("1. Click Export\n2. Pick CSV", "Click Export", "Click Download"),
                         "1. Click Download\n2. Pick CSV")

    def test_zero_or_many_matches_are_refused(self):
        self.assertFalse(unique_match.can_apply("1. Click Save", "Click Export")[0])
        self.assertFalse(unique_match.can_apply("Click Save. Click Save.", "Click Save")[0])


class RouteTest(unittest.TestCase):
    REG = {"ignore_globs": ["spec/**"], "scopes": {
        "invoices": {"code_globs": ["app/billing/invoices/**"], "owns_globs": ["app/billing/invoices/export/**"]},
        "reports": {"code_globs": ["app/reports/**", "app/billing/invoices/export/**"]},
        "core": {"shared": True, "code_globs": ["lib/**"]}}}

    def test_every_file_lands_somewhere_with_a_reason(self):
        out = route.route(["app/billing/invoices/list.rb", "app/billing/invoices/export/csv.rb", "lib/base.rb",
                           "spec/x_spec.rb", "app/unknown/thing.rb"], self.REG)
        self.assertEqual(sorted(out["scopes"]), ["invoices"])
        self.assertEqual(len(out["scopes"]["invoices"]), 2)
        self.assertEqual({u["file"]: u["reason"] for u in out["unrouted"]},
                         {"lib/base.rb": "shared code only", "spec/x_spec.rb": "no product code",
                          "app/unknown/thing.rb": "outside the registry"})


if __name__ == "__main__":
    unittest.main()
