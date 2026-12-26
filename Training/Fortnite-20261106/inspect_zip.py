import collections,hashlib,io,json,random,sys,zipfile
from pathlib import Path
from PIL import Image,ImageDraw,ImageOps
import yaml
archive_path=Path(sys.argv[1]); name=sys.argv[2]
root=Path(__file__).resolve().parent
with zipfile.ZipFile(archive_path) as z:
    names=z.namelist(); cfgs=[n for n in names if n.endswith('data.yaml')];assert cfgs
    cfg=yaml.safe_load(z.read(cfgs[0]));print(json.dumps(cfg,indent=2))
    imgs=sorted(n for n in names if Path(n).suffix.lower() in {'.jpg','.jpeg','.png'})
    rng=random.Random(26); selected=rng.sample(imgs,min(48,len(imgs)))
    sheet=Image.new('RGB',(6*256,8*220),'#171d24');draw=ImageDraw.Draw(sheet)
    index=[]
    for i,n in enumerate(selected):
        image=Image.open(io.BytesIO(z.read(n))).convert('RGB');w,h=image.size
        label=n.replace('/images/','/labels/').rsplit('.',1)[0]+'.txt'
        labels=z.read(label).decode('utf-8-sig').splitlines() if label in names else []
        pen=ImageDraw.Draw(image)
        for line in labels:
            parts=line.split()
            if len(parts)!=5:continue
            c,x,y,bw,bh=map(float,parts)
            pen.rectangle(((x-bw/2)*w,(y-bh/2)*h,(x+bw/2)*w,(y+bh/2)*h),outline='lime',width=max(1,w//400))
        image.thumbnail((252,188));x=(i%6)*256;y=(i//6)*220
        sheet.paste(image,(x,y));draw.text((x+2,y+190),str(i)+' '+Path(n).name[:30],fill='white')
        index.append({'index':i,'file':n,'shape':[w,h],'labels':labels})
    out=root/'review';out.mkdir(exist_ok=True)
    sheet.save(out/(name+'-sample.jpg'));(out/(name+'-sample.json')).write_text(json.dumps(index,indent=2))
    stats={'images':len(imgs),'splits':dict(collections.Counter(n.split('/')[0] for n in imgs)),
       'prefixes':collections.Counter(Path(n).name.split('.rf.')[0].split('_')[0] for n in imgs).most_common(25),
       'source':cfg.get('roboflow'),'classes':cfg.get('names'),'archive_sha256':hashlib.sha256(archive_path.read_bytes()).hexdigest()}
    (out/(name+'-stats.json')).write_text(json.dumps(stats,indent=2));print(json.dumps(stats,indent=2))
