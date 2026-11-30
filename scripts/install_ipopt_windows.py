"""Install the official Ipopt 3.14.20 binary privately in this workshop folder."""
from pathlib import Path
from hashlib import sha256
from urllib.request import urlopen
from zipfile import ZipFile
from io import BytesIO

ROOT = Path(__file__).resolve().parents[1]
URL = "https://github.com/coin-or/Ipopt/releases/download/releases/3.14.20/Ipopt-3.14.20-win64-msvs2022-md.zip"
EXPECTED = "1fd1de97d3e8e48c298f6ccf5ac91cbfc417b42c61262c08d193fd14117e9098"

with urlopen(URL,timeout=120) as response:
    archive=response.read()
if sha256(archive).hexdigest() != EXPECTED:
    raise ValueError("The download differs from the official release digest.")
dest = ROOT/"solver"/"bin"
dest.mkdir(parents=True, exist_ok=True)
with ZipFile(BytesIO(archive)) as z:
    for member in z.infolist():
        path = Path(member.filename)
        if path.parent.name=="bin" and (path.suffix==".dll" or path.name=="ipopt.exe"):
            (dest/path.name).write_bytes(z.read(member))
print("The notebooks will find Ipopt in", dest)
