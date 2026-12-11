from decimal import Decimal
import importlib.util
from pathlib import Path
import subprocess
import unittest


MODULE = Path(__file__).resolve().parents[1] / "tools" / "patch_live_buffer.py"
SPEC = importlib.util.spec_from_file_location("patch_live_buffer", MODULE)
buffer_patch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(buffer_patch)


class LiveBufferTests(unittest.TestCase):
    def test_startup_uses_newest_continuous_range(self):
        _, startup = buffer_patch.patch_points(Decimal("2.3"))[-1]
        subprocess.run(["node", "-e", '''
const assert = require("node:assert/strict");
function run(local, ranges) {
  const video = { currentTime: 0, buffered: {
    length: ranges.length,
    start(i) { return ranges[i][0]; },
    end(i) { return ranges[i][1]; }
  }};
  const player = {isLocal: local, video, start() {''' + startup + '''}};
  player.start();
  return video.currentTime;
}
assert.equal(run(true, [[2, 3.95], [100, 120]]), 117.7);
assert.equal(run(true, [[2, 8], [100, 101]]), 0);
assert.equal(run(false, [[2, 3.95], [100, 120]]), 2);
'''], check=True)

    def test_unknown_bundle_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "expected the original"):
            buffer_patch.patch_asset(b"unknown Protect build", Decimal("2.3"))


if __name__ == "__main__":
    unittest.main()
