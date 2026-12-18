import subprocess
import unittest
from pathlib import Path

import numpy as np

from doorbell_twin import Model


class HostParityTests(unittest.TestCase):
    @unittest.skipUnless(Path("build/host_inference.exe").exists(), "Compile the optional C++ host harness first")
    def test_cpp_matches_numpy(self):
        for index, name, shape in ((0, "word", (49, 13)), (1, "gesture", (100, 6))):
            model = Model(f"model_{name}.npz")
            n = int(np.prod(shape))
            pattern = (((np.arange(n) * 17) % 101 - 50) / 20).astype(np.float32).reshape(shape)
            raw = (model.mu + model.sd * pattern).astype(np.float32)
            output = subprocess.check_output(["build/host_inference.exe", str(index)], text=True)
            actual = np.fromstring(output, sep=" ")
            np.testing.assert_allclose(actual, model(raw), atol=2e-5, rtol=1e-4)


if __name__ == "__main__":
    unittest.main()
