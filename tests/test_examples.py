import contextlib
import ctypes as C
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from display import convert, stock, verify
from linux import cooling
from gpu import check


class Panel(unittest.TestCase):
    def test_format(self):
        self.assertEqual(convert.rgb565(255, 128, 0), 0xfc00)
        self.assertEqual(len(list(convert.rows())), 240)
        self.assertEqual(len(next(convert.rows())), 240)
        self.assertEqual(json.loads(stock.packet("ff00aa"))["ui"]["parameter"], "0xFF00AA")
        with self.assertRaises(ValueError):
            stock.packet("123456\n")
        with self.assertRaises(ValueError):
            verify.inspect(bytes(115800))

    def test_user_image(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "small.png"
            Image.new("RGB", (12, 22), (0, 0, 255)).save(file)
            self.assertEqual(list(convert.rows(file)), [[31] * 240] * 240)


class Cooling(unittest.TestCase):
    def test_sensors(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for i, sensor in enumerate(("cpu-thermal", "tj-thermal", "gpu-thermal")):
                zone = root / f"thermal_zone{i}"
                zone.mkdir()
                (zone / "type").write_text(sensor)
                if i < 2:
                    (zone / "temp").write_text(str(62100 + i))
            self.assertEqual(cooling.hottest(root), 62101)
            (root / "thermal_zone1/temp").write_text("80000")
            with self.assertRaisesRegex(RuntimeError, "High temperature"):
                cooling.hottest(root)
            (root / "thermal_zone1/temp").unlink()
            with self.assertRaisesRegex(RuntimeError, "unavailable"):
                cooling.hottest(root)

    def test_rpm_loss(self):
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(cooling, "notify") as notify, \
                patch.object(cooling, "hottest", return_value=41000), \
                patch.object(cooling.time, "sleep"), \
                patch.object(cooling, "read", side_effect=["0", "0", "0", "5100", "0", "5200", "0", "0"]):
            with self.assertRaisesRegex(RuntimeError, "Lost fan"):
                cooling.supervise(Path(folder))
            notify.assert_any_call("READY=1")
            self.assertEqual((Path(folder) / "pwm1_enable").read_text(), "0\n")


class SimulatedDriver:
    """Host-side argument and error checks only. No CUDA emulation."""
    def __init__(self):
        self.calls = []
        self.bad = False

    def __getattr__(self, symbol):
        def execute(*args):
            self.calls.append(symbol)
            if symbol == "cuDeviceGetCount":
                args[0]._obj.value = 1
            if symbol == "cuLaunchKernel":
                params = args[-2]
                self.answer = sum(C.c_uint32.from_address(params[i]).value for i in (1, 2))
            if symbol == "cuMemcpyDtoH_v2":
                args[0]._obj.value = self.answer + int(self.bad)
            return 0
        return execute


class Driver(unittest.TestCase):
    def test_results_and_cleanup(self):
        with contextlib.redirect_stdout(io.StringIO()) as log:
            mock = SimulatedDriver()
            check.check(mock, True)
            self.assertNotIn("cuLaunchKernel", mock.calls)
            check.check(mock)
            self.assertEqual(mock.calls.count("cuLaunchKernel"), 2)
            self.assertIn("PASS", log.getvalue())
            mock.bad = True
            with self.assertRaisesRegex(RuntimeError, "Unexpected GPU output"):
                check.check(mock)
            self.assertEqual(mock.calls[-3:], ["cuMemFree_v2", "cuModuleUnload", "cuCtxDestroy_v2"])
