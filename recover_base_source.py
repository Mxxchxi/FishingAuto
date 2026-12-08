"""One-time import of the pinned, public V1.8 release; never import user data."""
from pathlib import Path, PurePosixPath
import hashlib, tempfile, urllib.request, zipfile
ROOT=Path(__file__).resolve().parent
DEST=ROOT/"base_source"
URL="https://github.com/Mxxchxi/FishingAuto/releases/download/v1.8/FishingAuto.zip"
SHA="3b2af43361b1cf1ca280586de84e073307377c9f8f140efb6d9da840ac558dcc"
with tempfile.TemporaryDirectory() as tmp:
    zpath=Path(tmp)/"base.zip"
    urllib.request.urlretrieve(URL,zpath)
    assert hashlib.sha256(zpath.read_bytes()).hexdigest()==SHA
    with zipfile.ZipFile(zpath) as z:
        for item in z.infolist():
            p=PurePosixPath(item.filename)
            if item.is_dir() or p.parts[0]!="FishingAuto" or len(p.parts)<2:continue
            rel=PurePosixPath(*p.parts[1:])
            if ".." in rel.parts or "\\" in str(rel):raise ValueError(str(rel))
            if rel.name.lower() in {"key.txt","userkey.txt","adminkey.txt","config.json",".env"} or any(x.lower() in {"__pycache__",".git","logs","venv",".venv"} for x in rel.parts):continue
            if rel.suffix.lower() not in {".py",".png",".jpg",".jpeg",".bmp",".ico",".webp",".bat",".md",".txt",".json",".yaml",".yml"}:continue
            if rel.suffix.lower() in {".txt",".json",".yaml",".yml"} and rel.name.lower() not in {"requirements.txt","readme.txt"}:continue
            target=DEST.joinpath(*rel.parts)
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(z.read(item))
            print("Imported",rel)
    for name in ("main.py","settings.py","overlay.py"):
        assert (DEST/name).is_file(),name
(DEST/"ORIGIN.md").write_text("Pinned public release v1.8, SHA256 "+SHA+"\\n",encoding="utf-8")
