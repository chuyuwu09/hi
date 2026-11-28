import urllib.request
from pathlib import Path

out_file = Path("DesktopPet/spine_engine/pixi.min.js")
url = "https://cdnjs.cloudflare.com/ajax/libs/pixi.js/7.3.2/pixi.min.js"

print("Downloading pixi.min.js for offline standalone execution...")
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
with urllib.request.urlopen(req, timeout=30) as resp, out_file.open('wb') as f:
    f.write(resp.read())

print(f"Downloaded successfully: {out_file.stat().st_size} bytes")
