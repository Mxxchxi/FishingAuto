import tempfile,unittest,zipfile,hashlib
from pathlib import Path
from updater import manifest_digest,install_package,hash_file
class UpdateTests(unittest.TestCase):
    def fixture(self,p,version="1.14",unsafe=None):
        prefix="FishingAuto_V"+version+"/"
        with zipfile.ZipFile(p,"w") as z:
            z.writestr(prefix+"VERSION.txt",version+"\n")
            z.writestr(prefix+"FishingAuto.exe",b"synthetic executable; never executed")
            z.writestr(prefix+"_internal/assets/SHA256SUMS.json","{}")
            if unsafe:z.writestr(unsafe,"invalid")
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
                self.fixture(p,unsafe=unsafe)
                with self.assertRaises(ValueError):install_package(p,hash_file(p),"1.14",t/"versions",probe=False)
            self.assertFalse((t/"versions"/"v1.14").exists())
