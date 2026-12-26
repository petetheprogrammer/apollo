import hashlib, json, os, sys, urllib.request, zipfile
from pathlib import Path
from datetime import datetime, timezone

folder=Path(__file__).resolve().parent/'downloads'
folder.mkdir(exist_ok=True)
name,url,source,license_name=sys.argv[1:]
assert name.replace('-','').isalnum() and url.startswith('https://universe.roboflow.com/ds/')
target=folder/(name+'.zip')
if target.exists():
    raise SystemExit('Archive already exists; inspect instead of replacing.')
temporary=target.with_suffix('.zip.partial')
h=hashlib.sha256(); count=0
with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Apollo-Dataset-Preparation/1.0'}),timeout=60) as response, temporary.open('xb') as out:
    if not response.geturl().startswith('https://'): raise RuntimeError('HTTPS required')
    while block:=response.read(1024*1024):
        count+=len(block)
        if count>3*1024**3: raise RuntimeError('Unexpected archive size')
        h.update(block); out.write(block)
        if count%(32*1024*1024)==0: print(f'{name}: {count//1024//1024} MiB downloaded',flush=True)
with zipfile.ZipFile(temporary) as archive:
    if archive.testzip() is not None: raise RuntimeError('Archive CRC failed')
os.replace(temporary,target)
receipt={'source':source,'declared_license':license_name,'downloaded_utc':datetime.now(timezone.utc).isoformat(),'bytes':count,'sha256':h.hexdigest(),'archive':str(target)}
target.with_suffix('.receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2),flush=True)
