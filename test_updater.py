import tempfile,unittest,zipfile,hashlib
from pathlib import Path
from updater import manifest_digest,install_package,hash_file,newer_installed_executable
class UpdateTests(unittest.TestCase):
    def fixture(self,p,version="1.14",unsafe=None):
        prefix="FishingAuto_V"+version+"/"
        with zipfile.ZipFile(p,"w") as z:
            z.writestr(prefix+"VERSION.txt",version+"\n")
            z.writestr(prefix+"FishingAuto.exe",b"synthetic executable; never executed")
            z.writestr(prefix+"_internal/assets/SHA256SUMS.json","{}")
            if unsafe:z.writestr(unsafe.replace("\\","/"),"invalid")
        # Windows ZipInfo normalizes backslashes on write. Construct a raw
        # backslash fixture in both the local and central directory records.
        if unsafe and "\\" in unsafe:
            normalized=unsafe.replace("\\","/").encode("utf-8")
            raw=unsafe.encode("utf-8")
            data=p.read_bytes()
            assert data.count(normalized)==2
            p.write_bytes(data.replace(normalized,raw))
    def test_manifest(self):
        name="FishingAuto_V1.14.zip";h="a"*64
        self.assertEqual(manifest_digest((h+"  "+name+"\n").encode(),name),h)
        with self.assertRaises(ValueError):manifest_digest(b"bad",name)
    def test_side_by_side_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as t:
            t=Path(t);p=t/"a.zip";self.fixture(p)
            old=t/"versions"/"v1.13";old.mkdir(parents=True);(old/"FishingAuto.exe").write_bytes(b"old")
            new=install_package(p,hash_file(p),"1.14",t/"versions",probe=False)
            self.assertTrue(new.is_file());self.assertEqual((old/"FishingAuto.exe").read_bytes(),b"old")
            with self.assertRaises(FileExistsError):install_package(p,hash_file(p),"1.14",t/"versions",probe=False)
    def test_bad_hash_and_paths_fail_closed(self):
        with tempfile.TemporaryDirectory() as t:
            t=Path(t);p=t/"a.zip";self.fixture(p)
            with self.assertRaisesRegex(ValueError,"checksum"):install_package(p,"0"*64,"1.14",t/"versions",probe=False)
            for unsafe in ("../escape.txt","FishingAuto_V1.14/../../outside.txt","FishingAuto_V1.14/evil:stream","FishingAuto_V1.14/NUL","FishingAuto_V1.14/evil\\path"):
                with self.subTest(member=unsafe):
                    self.fixture(p,unsafe=unsafe)
                    with self.assertRaises(ValueError):install_package(p,hash_file(p),"1.14",t/"versions",probe=False)
            self.assertFalse((t/"versions"/"v1.14").exists())
    def test_original_shortcut_uses_latest_complete_install(self):
        with tempfile.TemporaryDirectory() as t:
            home=Path(t);versions=home/"versions";archive=home/"update.zip"
            for version in ("1.14","1.15"):
                self.fixture(archive,version)
                latest=install_package(archive,hash_file(archive),version,versions,probe=False)
            (versions/"v1.16").mkdir()
            original=home/"FishingAuto.exe"
            self.assertEqual(newer_installed_executable("1.13",original,versions),latest.resolve())
            self.assertIsNone(newer_installed_executable("1.15",original,versions))
            self.assertIsNone(newer_installed_executable("1.14",versions/"v1.14"/"FishingAuto.exe",versions))
