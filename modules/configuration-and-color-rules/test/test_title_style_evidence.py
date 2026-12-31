from pathlib import Path
import sys
import unittest


bootstrap_dir = next(
    parent / "bin" for parent in Path(__file__).resolve().parents
    if (parent / "bin" / "tuicolors_bootstrap.py").is_file()
)
sys.path.insert(0, str(bootstrap_dir))

from tuicolors_bootstrap import add_module_paths

add_module_paths()

from tuicolors_themes import Rule
from tuicolors_visuals import TitleSubstitution, visual_rule


class TitleStyleEvidenceTests(unittest.TestCase):
    # @proves s-ty6q9p
    # @proves s-tt8k2r
    # @proves s-td4m7v
    # @proves s-tr5c8n
    # {#ut-j6w2qb}
    def test_title_variables_preserve_literal_context_and_sed_captures(self):
        expression = (
            r"s#(job)/#($app) ${app}-run: $dir ${dir}/log: "
            r"\1 & \$app \${dir} $application $dir_name#g"
        )
        title = TitleSubstitution.parse(expression)
        app = r"co\dex&$dir"
        directory = Path(r"/work/\1&$app")
        replacement = (
            f"({app}) {app}-run: {directory} {directory}/log: "
            "job job/ $app ${dir} $application $dir_name"
        )
        self.assertEqual(
            title.apply("job/ + job/", app=app, directory=directory),
            f"{replacement} + {replacement}",
        )

    # @proves s-bc7h4m
    # {#ut-q9k3nt}
    def test_cursor_shape_accepts_box_and_existing_steady_and_blinking_forms(self):
        for shape in ("block", "box", "bar", "underline"):
            for value in (shape, f"blinking {shape}"):
                with self.subTest(value=value):
                    rule = Rule("shape", value, Path("style.yml"), None, (), None)
                    self.assertEqual(
                        visual_rule("cursor.shape", rule, "status(working)").value,
                        value,
                    )
        rule = Rule("shape", "outline", Path("style.yml"), None, (), None)
        with self.assertRaisesRegex(ValueError, r"cursor\.shape: expected"):
            visual_rule("cursor.shape", rule, "status(working)")
