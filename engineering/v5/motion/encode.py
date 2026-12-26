"""Assemble Cycles frames into the dashboard loop and inspect the decoded stream."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import csv
import shutil
import json
import re
import subprocess

import imageio_ffmpeg
import numpy as np
from PIL import Image

DIR = Path(__file__).resolve().parent
OUT = DIR.parent / "outputs"


def inspector(rows):
    page = DIR/"inspect.html"
    angles = [[float(r[key]) for key in ("yaw_deg","pitch_deg","roll_deg","wag_deg")] for r in rows]
    payload = json.dumps(angles, separators=(",",":"))
    text, n = re.subn(r"^const poses = .*;$","const poses = "+payload+";",page.read_text(),flags=re.M)
    if n != 1:
        raise ValueError("Missing inspector data anchor")
    page.write_text(text)


def encode(path):
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT) as staging:
        movie = Path(staging)/"greeting.mp4"
        render_and_check(path, movie)
        movie.replace(OUT/"greeting.mp4")


def render_and_check(path, movie):
    with (DIR/"greeting-poses.csv").open() as handle:
        rows = list(csv.DictReader(handle))
    count=len(rows)-1  # omit repeated endpoint
    rate=round(1/float(rows[1]["time_s"]))
    assert count==168 and rate==24
    size=None
    for index in range(1,count+1):
        with Image.open(path/f"{index:04}.png") as im:
            if not size:
                size=im.size
            assert im.size==size
            im.verify()
    ff=imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run([ff,"-hide_banner","-loglevel","error","-y","-framerate",str(rate),
                    "-start_number","1","-i",str(path/"%04d.png"),"-frames:v",str(count),
                    "-an","-vf","scale=out_color_matrix=bt709,format=yuv420p","-c:v","libx264",
                    "-preset","medium","-crf","15","-colorspace","bt709","-color_trc","bt709",
                    "-color_primaries","bt709","-g",str(rate),"-movflags","+faststart",str(movie)],check=True)
    stream=imageio_ffmpeg.read_frames(str(movie),pix_fmt='rgb24')
    meta=next(stream)
    print(meta)
    assert meta["fps"]==rate and tuple(meta["size"])==size
    assert abs(meta["duration"]-count/rate) < .02 and not meta.get("audio_codec")
    sample={}
    seen=0
    for i,b in enumerate(stream,1):
        if i in (1,24,54,77,85,131,141,count):
            sample[i]=np.frombuffer(b,dtype=np.uint8).reshape((size[1],size[0],3)).astype(float)
        seen+=1
    assert seen==count
    for a,b in [(24,54),(77,85),(131,141),(1,count)]:
        diff=np.abs(sample[a]-sample[b]).mean(axis=2)
        changed=np.count_nonzero(diff>12)/diff.size
        print(a,b,"changed fraction at 12 RGB levels",round(changed,4))
        if b != count:
            assert changed>.01, "Movement too small"
        else:
            assert changed<.02, "Loop seam mismatch"
    shutil.copyfile(path/"0024.png", OUT/"greeting-poster.png")
    inspector(rows[:-1])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frames",type=Path)
    encode(parser.parse_args().frames)
