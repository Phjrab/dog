"""Export the read-only comparison as one file for an offline phone or PC."""
import base64
from pathlib import Path
import re
import sys

assets=Path(__file__).resolve().parents[1]/'static'

def export(out):
    html=(assets/'paired.html').read_text()
    html=re.sub(r'<link rel="stylesheet" href="([\w.-]+)">',
                lambda m:'<style>'+(assets/m[1]).read_text()+'</style>',html)
    html=re.sub(r'<script src="([\w.-]+)"></script>',
                lambda m:'<script>'+(assets/m[1]).read_text().replace('</script','<\\/script')+'</script>',html)
    dog=base64.b64encode((assets.parent/'examples'/'Tricolor.glb').read_bytes()).decode()
    html=html.replace('</main>','</main><script>window.MomoExample="'+dog+'"</script>')
    icon=base64.b64encode((assets/'icon.svg').read_bytes()).decode()
    html=html.replace('src="icon.svg"','src="data:image/svg+xml;base64,'+icon+'"')
    license_text=(assets.parent/'viewer'/'THREE-LICENSE.txt').read_text()
    out.write_text(html+'\n<!--\n'+license_text+'\n-->\n')

if __name__=='__main__':
    export(Path(sys.argv[1]))
