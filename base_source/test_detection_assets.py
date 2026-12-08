import unittest,tempfile,shutil,hashlib,json,queue
from pathlib import Path
from unittest.mock import patch,Mock
import cv2
import numpy as np
from detector import find_bar_edges,Detector,load_templates,validate_frame,AssetError,FrameError,ASSET_DIR,TEMPLATE_LIMITS
from settings import DEFAULT

class BarDetectionTests(unittest.TestCase):
    def test_edges_track_bar_height_in_full_frame(self):
        detector = Detector()
        upper = 360
        for height in (26, 40, 65, 90, 125, 350):
            with self.subTest(height=height):
                gray = np.random.default_rng(17).integers(80, 120, (1080, 1920), dtype=np.uint8)
                for name, y, x in (("mini", 255, 920), ("top0", upper, 1224),
                                   ("bottom0", upper + height - 12, 1224)):
                    template = detector.templates[name]
                    h, w = template.shape
                    gray[y:y+h, x:x+w] = template
                result = detector.detect(cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR))
                self.assertEqual(result["state"], "mini")
                self.assertEqual(result["bar"], (upper, upper + height))

    def test_edges_require_same_column_order_and_confidence(self):
        top = np.zeros((40, 2), dtype=np.float32)
        bottom = np.zeros_like(top)
        top[10, 0] = 1.0
        bottom[4, 0] = 1.0
        bottom[26, 1] = 1.0
        bottom[26, 0] = 0.2
        self.assertIsNone(find_bar_edges(top, bottom, 14, 0.93))
        bottom[26, 0] = 0.8
        self.assertEqual(find_bar_edges(top, bottom, 14, 0.93), (10, 26))


class AssetTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/"ทดสอบชื่อไทย_日本語_é"/"assets"
        shutil.copytree(ASSET_DIR,self.root)
    def test_unicode_path_and_pixel_parity(self):
        actual=load_templates(self.root)
        self.assertEqual(set(actual),set(TEMPLATE_LIMITS))
        for name,t in actual.items():
            # Legacy imread on ASCII filename; compare exact decoded pixel values.
            with tempfile.TemporaryDirectory(prefix="fa_ascii_") as temp:
                f=Path(temp)/"sample.png";shutil.copyfile(self.root/(name+".png"),f)
                expected=cv2.imread(str(f),cv2.IMREAD_GRAYSCALE)
                if expected is None:
                    expected=cv2.imdecode(np.frombuffer(f.read_bytes(),np.uint8),cv2.IMREAD_GRAYSCALE)
                np.testing.assert_array_equal(t,expected)
        original=Detector();unicode_detector=Detector(asset_dir=self.root)
        rng=np.random.default_rng(7)
        frame=rng.integers(0,256,(1080,1920,3),dtype=np.uint8)
        self.assertEqual(original.detect(frame),unicode_detector.detect(frame))
    def test_personal_capture_is_local_and_corrupt_file_falls_back(self):
        from detector import STATE_ROIS
        from template_capture import save_template
        personal = self.root.parent / "personal"
        custom = np.random.default_rng(3).integers(0,256,(16,20),dtype=np.uint8)
        path = personal / "success.png"
        save_template(path, "success", custom)
        (personal / "bite.png").write_bytes(b"corrupt")
        detector = Detector(asset_dir=self.root, personal_dir=personal)
        self.assertEqual(set(detector.personal_templates), {"success"})
        np.testing.assert_array_equal(detector.personal_templates["success"], custom)
        frame = np.zeros((1080,1920),np.uint8)
        x,y,w,h = STATE_ROIS["success"]
        frame[y:y+16,x:x+20] = custom
        self.assertGreater(detector.match(frame,"success",(x,y,w,h)), .99)
        with self.assertRaises(ValueError):
            save_template(path,"success",np.zeros((16,20),np.uint8))
        np.testing.assert_array_equal(Detector(personal_dir=personal).personal_templates["success"],custom)
        path.unlink()
        self.assertFalse(Detector(personal_dir=personal).personal_templates)

    def test_trial_video_roundtrip_and_seek(self):
        from template_capture import open_replay_writer
        path = Path(self.tmp.name) / "trial.avi"
        writer = open_replay_writer(path)
        try:
            for level in (50, 180, 230):
                writer.write(np.full((1080,1920,3),level,dtype=np.uint8))
        finally:
            writer.release()
        clip = cv2.VideoCapture(str(path), cv2.CAP_OPENCV_MJPEG)
        try:
            self.assertTrue(clip.isOpened())
            self.assertEqual(int(clip.get(cv2.CAP_PROP_FRAME_COUNT)),3)
            self.assertTrue(clip.set(cv2.CAP_PROP_POS_FRAMES,1))
            ok, frame = clip.read()
            self.assertTrue(ok)
            self.assertEqual(frame.shape,(1080,1920,3))
            self.assertAlmostEqual(float(frame.mean()),180,delta=4)
        finally:
            clip.release()

    def test_missing(self):
        (self.root/"mini.png").unlink()
        with self.assertRaisesRegex(AssetError,"ASSET_MISSING: .*mini.png"):load_templates(self.root)
    def test_empty(self):
        (self.root/"bite.png").write_bytes(b"")
        with self.assertRaisesRegex(AssetError,"ASSET_EMPTY: .*bite.png"):load_templates(self.root)
    def test_corrupt_and_wrong_size(self):
        (self.root/"SHA256SUMS.json").unlink(missing_ok=True)
        f=self.root/"success.png";f.write_bytes(b"not a PNG")
        with self.assertRaisesRegex(AssetError,"ASSET_DECODE_FAILED: .*success.png"):load_templates(self.root)
        f.write_bytes(cv2.imencode(".png",np.zeros((81,121),np.uint8))[1].tobytes())
        with self.assertRaisesRegex(AssetError,"ASSET_SIZE_INVALID: .*success.png"):load_templates(self.root)
    def test_checksum(self):
        hashes={n:hashlib.sha256((self.root/(n+".png")).read_bytes()).hexdigest() for n in TEMPLATE_LIMITS}
        (self.root/"SHA256SUMS.json").write_text(json.dumps(hashes),encoding="utf-8")
        with (self.root/"wait.png").open("ab") as f:f.write(b"changed")
        with self.assertRaisesRegex(AssetError,"ASSET_HASH_MISMATCH: .*wait.png"):load_templates(self.root)
    def test_frame_validation(self):
        d=Detector()
        for frame in (None,np.empty((0,0,3),np.uint8),np.zeros((10,10),np.uint8),np.zeros((10,10,4),np.uint8),np.zeros((10,10,3),np.float32)):
            with self.subTest(frame_type=type(frame)):
                with self.assertRaises(FrameError):d.detect(frame)
        good=np.zeros((720,1280,3),np.uint8)
        self.assertIs(validate_frame(good,3),good)
        self.assertIn("state",d.detect(good))
    def test_asset_failure_engine_cleanup(self):
        import main
        events=queue.Queue()
        with patch.object(main,"Keys") as keys,patch.object(main,"Detector",side_effect=AssetError("ASSET_MISSING: mini.png")),patch.object(main,"DesktopCapture") as capture:
            engine=main.Engine(DEFAULT.copy(),events)
            engine.run()
            capture.assert_not_called();keys.return_value.release.assert_called_once()
        result=list(events.queue)
        self.assertIn(("error","ASSET_MISSING: mini.png"),result)
        self.assertEqual(result[-1],("done",None))
        self.assertIsNone(engine.latest)
    def test_none_capture_engine_cleanup(self):
        import main
        events=queue.Queue()
        with patch.object(main,"Keys") as keys,patch.object(main,"DesktopCapture") as capture,patch.object(main.U,"GetForegroundWindow",return_value=1),patch.object(main.U,"IsIconic",return_value=False),patch.object(main,"window_title",return_value="FiveM"),patch.object(main,"region",return_value=dict(left=0,top=0,width=1920,height=1080)):
            capture.return_value.__enter__.return_value.grab.return_value=None
            engine=main.Engine(DEFAULT.copy(),events);engine.run()
            keys.return_value.release.assert_called_once()
            keys.return_value.tap.assert_not_called();keys.return_value.hold.assert_not_called()
        result=list(events.queue)
        self.assertIn(("error","CAPTURE_FRAME_EMPTY: received None"),result)
        self.assertEqual(result[-1],("done",None))
