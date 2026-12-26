"""Inspect labeled image archives as data; no archive programs are extracted."""
import collections, concurrent.futures, hashlib, io, json, math, random, re, sys, zipfile
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageOps
import yaml

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'expansion-audit'; OUT.mkdir(exist_ok=True)
archive=Path(sys.argv[1]); ident=sys.argv[2]

def phash(image):
    arr=np.asarray(image.convert('L').resize((32,32)),np.float32)
    d=cv2.dct(arr)[:8,:8].ravel(); b=d>np.median(d[1:]);b[0]=False
    return int.from_bytes(np.packbits(b).tobytes(),'big')

with zipfile.ZipFile(archive) as z:
    cfg=yaml.safe_load(z.read('data.yaml'))
    files=set(z.namelist()); images=sorted(n for n in files if Path(n).suffix.lower() in ('.jpg','.jpeg','.png'))
    def read_one(pair):
        i,n=pair
        raw=z.read(n); im=Image.open(io.BytesIO(raw)).convert('RGB')
        ln=n.replace('/images/','/labels/').rsplit('.',1)[0]+'.txt'
        labels=[]; errors=[]
        if ln not in files:errors.append('missing_label_file')
        for line in z.read(ln).decode('utf-8-sig').splitlines() if ln in files else []:
            p=line.split()
            if len(p)!=5: errors.append('non_box_annotation');continue
            c,x,y,w,h=map(float,p)
            if c!=int(c) or not all(map(math.isfinite,(c,x,y,w,h))) or not(0<=x<=1 and 0<=y<=1 and 0<w<=1 and 0<h<=1):
                errors.append('invalid_box'); continue
            labels.append([int(c),x,y,w,h])
        base=Path(n).name.split('.rf.')[0]
        mirrors=[im,ImageOps.mirror(im)]
        small=np.asarray(im.resize((64,64)))
        corners=np.concatenate([small[:4,:4].reshape(-1,3),small[:4,-4:].reshape(-1,3),small[-4:,:4].reshape(-1,3),small[-4:,-4:].reshape(-1,3)])
        row={'id':ident,'index':i,'file':n,'base':base,'labels':labels,'errors':errors,
             'bytes_sha256':hashlib.sha256(raw).hexdigest(),'shape':list(im.size),
             'pixel_sha256':hashlib.sha256(str(im.size).encode()+im.tobytes()).hexdigest(),
             'phash':[phash(p) for p in mirrors],
             'black_corner_fraction':float(np.mean(corners.max(axis=1)<15))}
        return row
    rows=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for row in pool.map(read_one,enumerate(images)):
            rows.append(row)
            if len(rows)%10000==0:print(f'Audited {len(rows)} / {len(images)}',flush=True)
    (OUT/(ident+'-index.json')).write_text(json.dumps(rows))
    counts=collections.Counter(str(b[0]) for r in rows for b in r['labels'])
    digest=hashlib.sha256()
    with archive.open('rb') as handle:
        for block in iter(lambda:handle.read(8*1024*1024),b''):digest.update(block)
    stats={'archive':str(archive),'sha256':digest.hexdigest(),
           'source':cfg.get('roboflow'),'classes':cfg.get('names'),'images':len(rows),'class_boxes':dict(counts),
           'negative_images':sum(not r['labels'] for r in rows),'invalid_images':sum(bool(r['errors']) for r in rows),
           'unique_base_names':len({r['base'] for r in rows}),'unique_pixel_hashes':len({r['pixel_sha256'] for r in rows}),
           'prefixes':collections.Counter(re.split(r'[_-]',r['base'])[0] for r in rows).most_common(35)}
    (OUT/(ident+'-stats.json')).write_text(json.dumps(stats,indent=2))
    rng=random.Random(36); samples=rng.sample(rows,min(144,len(rows)))
    # Extra views for every uncommon class; ensures Team semantics are inspected.
    for cls in counts:
        if cls!='0':samples+=rng.sample([r for r in rows if any(b[0]==int(cls) for b in r['labels'])],min(24,sum(any(b[0]==int(cls) for b in r['labels']) for r in rows)))
    for page in range((len(samples)+47)//48):
        sheet=Image.new('RGB',(1536,1760),'#17202a');draw=ImageDraw.Draw(sheet)
        for i,r in enumerate(samples[page*48:(page+1)*48]):
            im=Image.open(io.BytesIO(z.read(r['file']))).convert('RGB');im=ImageOps.contain(im,(252,188));w,h=im.size
            p=ImageDraw.Draw(im)
            for c,x,y,bw,bh in r['labels']:
                col='lime' if c==0 else 'magenta';p.rectangle(((x-bw/2)*w,(y-bh/2)*h,(x+bw/2)*w,(y+bh/2)*h),outline=col,width=2)
                p.text((max(0,(x-bw/2)*w),max(0,(y-bh/2)*h)),str(c),fill=col)
            x=(i%6)*256;y=(i//6)*220;sheet.paste(im,(x,y));draw.text((x+2,y+190),f"{r['index']} {r['base'][:24]}",fill='white')
        sheet.save(OUT/f'{ident}-sample-{page+1}.jpg')
    print(json.dumps(stats,indent=2))
