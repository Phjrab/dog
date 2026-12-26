"""Static 3D example from the V5 four-colour exterior. A visual sample, not a slicer file."""
from pathlib import Path
import json
import struct

base=Path(__file__).resolve().parents[2]
data=(base/'shell/printed-greeting.glb').read_bytes()
n=struct.unpack_from('<I',data,12)[0]
gltf=json.loads(data[20:20+n])
gltf.pop('animations')
meta=json.dumps(gltf,separators=(',',':')).encode()
meta+=b' '*(-len(meta)%4)
chunks=struct.pack('<I4s',len(meta),b'JSON')+meta+data[20+n:]
(base/'universal/Maltese-display.glb').write_bytes(struct.pack('<4sII',b'glTF',2,12+len(chunks))+chunks)
