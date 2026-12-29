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

from tuicolors_monitor import Repaint


class RepaintTests(unittest.TestCase):
    # @proves s-tc0005
    # @proves s-tc0006
    # @proves s-tc0007
    # {#ut-afrkf5}
    def test_repaint_waits_for_output_without_extending_the_deadline(self):
        output = 0
        repaints = []
        repaint = Repaint(lambda: repaints.append(True), lambda: output)
        repaint.update(0, changed=True, wrote=True)
        output = 1
        repaint.observe_output()
        repaint.update(0.5, changed=False, wrote=False)
        self.assertEqual(repaints, [])

        repaint.update(1, changed=True, wrote=True)
        output = 2
        repaint.update(1.25, changed=True, wrote=True)
        repaint.observe_output()
        repaint.update(1.49, changed=False, wrote=False)
        self.assertEqual(repaints, [])
        repaint.update(1.5, changed=False, wrote=False)
        self.assertEqual(repaints, [True])

        repaint.update(1.75, changed=False, wrote=True)
        repaint.update(2.3, changed=False, wrote=False)
        self.assertEqual(repaints, [True])
