import io,json,zipfile,sys
from pathlib import Path
from PIL import Image,ImageDraw
root=Path(__file__).resolve().parent
archive=Path(sys.argv[1]);name=sys.argv[2]
with zipfile.ZipFile(archive) as z:
    names=set(z.namelist())
    imgs=sorted(n for n in names if Path(n).suffix.lower() in {'.jpg','.jpeg','.png'})
    index=[]
    for page in range((len(imgs)+59)//60):
        sheet=Image.new('RGB',(6*240,10*195),'#171d24');d=ImageDraw.Draw(sheet)
        for slot,n in enumerate(imgs[page*60:(page+1)*60]):
            i=page*60+slot
            im=Image.open(io.BytesIO(z.read(n))).convert('RGB');w,h=im.size
            label=n.replace('/images/','/labels/').rsplit('.',1)[0]+'.txt'
            labels=z.read(label).decode('utf-8-sig').splitlines() if label in names else []
            pen=ImageDraw.Draw(im)
            for line in labels:
                parts=line.split()
                if len(parts)!=5:continue
                c,x,y,bw,bh=map(float,parts)
                color='lime' if c==0 else 'cyan'
                pen.rectangle(((x-bw/2)*w,(y-bh/2)*h,(x+bw/2)*w,(y+bh/2)*h),outline=color,width=max(1,w//250))
                pen.text(((x-bw/2)*w,(y-bh/2)*h),str(int(c)),fill=color)
            im.thumbnail((236,165));x=slot%6*240;y=slot//6*195
            sheet.paste(im,(x,y));d.text((x+2,y+165),str(i)+' '+Path(n).name[:27],fill='white')
            index.append({'index':i,'file':n,'labels':labels})
        sheet.save(root/'review'/f'{name}-all-{page:02d}.jpg')
    (root/'review'/f'{name}-all-index.json').write_text(json.dumps(index,indent=2))
print(f'{len(imgs)} images / {(len(imgs)+59)//60} review pages')
