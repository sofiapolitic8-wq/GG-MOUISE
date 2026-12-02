import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gamingcc.adb import parse_devices
from gamingcc.scrcpy_args import TEXTURE_RE, build_args, orientation_args, parse_version, stream_geometry
from gamingcc.geometry import aspect_ok, fit_size
from gamingcc.settings import Settings
from gamingcc import CREDIT

SAMPLE = """* daemon not running; starting now at tcp:5037
* daemon started successfully
List of devices attached
R58M12ABCDE            device usb:1-1 product:o1sxeea model:SM_G991B device:o1s transport_id:3
0123456789ABCDEF       unauthorized usb:1-2 transport_id:4
emulator-5554          offline transport_id:5
192.168.1.20:5555      device product:x model:Pixel_7 device:y transport_id:6
ABC123                 no permissions (user in plugdev group; are your udev rules wrong?); see [http://developer.android.com/tools/device.html]
"""


class T(unittest.TestCase):
    def test_parse_devices(self):
        d = parse_devices(SAMPLE)
        self.assertEqual([x.serial for x in d],
                         ["R58M12ABCDE", "0123456789ABCDEF", "emulator-5554", "192.168.1.20:5555", "ABC123"])
        self.assertTrue(d[0].ready and d[0].is_usb and d[0].model == "SM_G991B")
        self.assertEqual(d[1].state, "unauthorized"); self.assertFalse(d[1].ready)
        self.assertEqual(d[2].state, "offline")
        self.assertFalse(d[3].is_usb)
        self.assertEqual(d[4].state, "no permissions")

    def test_parse_empty(self):
        self.assertEqual(parse_devices("List of devices attached\n\n"), [])

    def test_build_args(self):
        s = Settings()
        a = build_args(s, "SER", "GCC-1")
        self.assertIn("--no-audio", a); self.assertNotIn("--window-borderless", a)
        self.assertEqual(a[a.index("--max-size") + 1], "1280")
        self.assertIn("--stay-awake", a); self.assertNotIn("--no-control", a)
        s.view_only, s.max_size, s.fullscreen = True, 0, True
        a = build_args(s, "SER", "GCC-1")
        self.assertIn("--no-control", a); self.assertNotIn("--max-size", a)
        self.assertIn("--fullscreen", a); self.assertNotIn("--stay-awake", a)

    def test_version(self):
        self.assertEqual(parse_version("scrcpy 3.1 <https://github.com/Genymobile/scrcpy>"), (3, 1))
        self.assertEqual(parse_version("scrcpy 2.4.1"), (2, 4, 1))
        self.assertIsNone(parse_version("garbage"))

    def test_settings_roundtrip(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "s.json"
            s = Settings(max_fps=90, codec="h265"); s.save(p)
            r = Settings.load(p)
            self.assertEqual((r.max_fps, r.codec), (90, "h265"))
            p.write_text('{"max_fps":"bad","codec":"av1","unknown":1}')
            r = Settings.load(p)
            self.assertEqual((r.max_fps, r.codec), (60, "av1"))
            p.write_text("not json"); self.assertEqual(Settings.load(p).max_fps, 60)

    def test_stream(self):
        x, y, w, h = stream_geometry(1920, 1080, 1080, 2340)
        self.assertEqual(h, 918); self.assertEqual(w, 424); self.assertEqual(x, 1920 - 424 - 20)
        self.assertTrue(0 <= y and y + h <= 1080)
        x, y, w, h = stream_geometry(1920, 1080, 2340, 1080)      # landscape
        self.assertLessEqual(w, 960)
        a = build_args(Settings(render_driver="software"), "S", "ROSHAN.PY", ["--window-x", "5"])
        self.assertEqual(a[a.index("--window-title") + 1], "ROSHAN.PY")
        self.assertIn("software", a); self.assertEqual(a[-2:], ["--window-x", "5"])

    def test_rotation_fit(self):
        self.assertEqual(fit_size(424, 918, 2340, 1080, 5000, 5000), (918, 424))   # to landscape
        self.assertEqual(fit_size(918, 424, 1080, 2340, 5000, 5000), (424, 918))   # back to portrait
        w, h = fit_size(424, 918, 2340, 1080, 800, 600)
        self.assertTrue(w <= 800 and h <= 600 and aspect_ok(w, h, 2340, 1080))
        self.assertFalse(aspect_ok(424, 918, 2340, 1080)); self.assertTrue(aspect_ok(424, 918, 1080, 2340))

    def test_orientation(self):
        self.assertEqual(orientation_args("auto"), [])
        self.assertEqual(orientation_args("90", (3, 1)), ["--capture-orientation=@90"])
        self.assertEqual(orientation_args("lock", (2, 4)), ["--lock-video-orientation"])
        self.assertEqual(orientation_args("270", (2, 4)), ["--lock-video-orientation=270"])
        self.assertIn("--capture-orientation=@", build_args(Settings(orientation="lock"), "S", "T", None, (3, 1)))

    def test_texture_log(self):
        self.assertEqual(TEXTURE_RE.search("INFO: Initial texture: 1080x2340").groups(), ("1080", "2340"))
        self.assertEqual(TEXTURE_RE.search("INFO: New texture: 2340x1080").groups(), ("2340", "1080"))
        self.assertIsNone(TEXTURE_RE.search("INFO: Renderer: direct3d"))

    def test_view_only_no_screen_off(self):
        a = build_args(Settings(view_only=True, turn_screen_off=True), "S", "T")
        self.assertNotIn("--turn-screen-off", a); self.assertIn("--no-control", a)

    def test_audio_flag(self):
        self.assertIn("--no-audio", build_args(Settings(), "S", "T"))
        self.assertNotIn("--no-audio", build_args(Settings(audio=True), "S", "T"))

    def test_credit(self):
        self.assertEqual(CREDIT, "CREDIT \u2014 ROSHAN.PY")


if __name__ == "__main__":
    unittest.main()
