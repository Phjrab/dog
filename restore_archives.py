"""Reassemble exact ZIPs from the GitHub parts and check their SHA-256."""
from pathlib import Path
import hashlib, shutil, zipfile, tempfile
root=Path(__file__).resolve().parent
for line in (root/'ORIGINALS.sha256').read_text().splitlines():
    checksum,name=line.split('  ',1)
    file=root/name
    if file.exists():
        assert hashlib.file_digest(file.open('rb'),'sha256').hexdigest()==checksum,name
        continue
    parts=sorted(file.parent.glob(file.name+'.part-*'))
    if not parts:raise FileNotFoundError(name)
    assert [p.suffix for p in parts]==[f'.part-{i:02d}' for i in range(len(parts))],name
    with tempfile.NamedTemporaryFile(dir=file.parent,delete=False) as out:
        stage=Path(out.name)
        try:
            for part in parts:
                with part.open('rb') as f:shutil.copyfileobj(f,out)
            out.flush()
            with stage.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==checksum,name
            with zipfile.ZipFile(stage) as z:assert z.testzip() is None,name
            stage.replace(file)
        finally:stage.unlink(missing_ok=True)
    print('Verified:',name)
