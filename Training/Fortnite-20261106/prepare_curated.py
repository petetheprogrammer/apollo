"""Reviewed local data preparation. Reads images/labels only, never archive code."""
import collections,hashlib,io,json,math,re,zipfile
from pathlib import Path
import numpy as np
from PIL import Image,ImageOps
import cv2
import yaml

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'curated-v1'
assert not OUT.exists(), 'Never overwrite a prepared dataset'
sources=[
 {'id':'enemy','archive':r'C:\Users\proxs\Downloads\Fortnite enemy.v4i.yolov8.zip',
  'author':'Fortnite','url':'https://universe.roboflow.com/fortnite-kzf4e/fortnite-enemy-foc13/dataset/4',
  'project':'fortnite-enemy-foc13','version':4,'license':'CC BY 4.0','map':{0:0}},
 {'id':'v2','archive':r'C:\Users\proxs\Downloads\fortnite v2.v1i.yolov8.zip',
  'author':'Fortnite','url':'https://universe.roboflow.com/fortnite-e1zay/fortnite-v2/dataset/1',
  'project':'fortnite-v2','version':1,'license':'CC BY 4.0','map':{0:0}},
]
menu={0,20,21,37,227,228,244,245,270,312,322,323,324,325,332,333,334,528,539,842,843,848,853,854,855,869,873,917}
ambiguous={45,48,54,62,98,148,189,215,226,339,404,659,760,774,818,819,823,825,864,874}
reject_log=[]; rows=[]
def excluded(source,index,file,reason):
    reject_log.append({'source':source,'index':index,'file':file,'reason':reason})
def phash(im):
    a=np.asarray(im.convert('L').resize((32,32)),dtype=np.float32)
    a=cv2.dct(a)[:8,:8].ravel(); bits=a>np.median(a[1:]);bits[0]=False
    return int.from_bytes(np.packbits(bits).tobytes(),'big')
for source in sources:
    archive=Path(source['archive']);source['archive_sha256']=hashlib.sha256(archive.read_bytes()).hexdigest()
    source['attribution']='Source dataset by '+source['author']+' via Roboflow Universe; CC BY 4.0. Images selected, duplicates removed, labels remapped; original archives retained.'
    review=json.loads((ROOT/'review'/f"{source['id']}-all-index.json").read_text())
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for item in review:
            idx=item['index']; name=item['file'];base=Path(name).name.split('.rf.')[0]
            reason=None
            if source['id']=='enemy':
                if idx in menu:reason='menu_or_promotional_art'
                elif idx in ambiguous or base.startswith('Schermopname') or 'screenshot_20230219' in base.lower():reason='ambiguous_self_or_inconsistent_boxes'
            else:
                frame=int(re.search(r'mp4-(\d+)',base).group(1))
                if frame>=292 or 94<=frame<=134 or 190<=frame<=224 or 280<=frame<=286:reason='menus_respawn_or_transition'
            if reason:
                excluded(source['id'],idx,name,reason);continue
            data=z.read(name); im=Image.open(io.BytesIO(data)).convert('RGB')
            labels=[]; invalid=False
            for line in item['labels']:
                parts=line.split()
                if len(parts)!=5:invalid=True;break
                c,x,y,w,h=map(float,parts)
                if c!=int(c) or not all(map(math.isfinite,(c,x,y,w,h))) or not (0<=x<=1 and 0<=y<=1 and 0<w<=1 and 0<h<=1):invalid=True;break
                if int(c) in source['map']:labels.append((source['map'][int(c)],x,y,w,h))
            if invalid:
                excluded(source['id'],idx,name,'invalid_annotation');continue
            pixelhash=hashlib.sha256(str(im.size).encode()+im.tobytes()).hexdigest()
            mirrored=ImageOps.mirror(im)
            mirrorhash=hashlib.sha256(str(im.size).encode()+mirrored.tobytes()).hexdigest()
            group=source['id']+':'+base
            forced_train=False
            if source['id']=='v2':group='video:fortnite-v2';forced_train=True
            elif base.startswith('VID1_'):group='video:VID1';forced_train=True
            elif base.startswith('frame_'):group='video:merged-frame-sources';forced_train=True
            elif re.match(r'20\d\d-\d\d-\d\d-',base):group='video:'+base.split('_mp4')[0]
            elif '2023-02-10' in base:group='video:2023-02-10'
            elif base.startswith('Fortnite-Screenshot-'):group='video:Fortnite-Screenshot-2022'
            elif base.startswith('Fortnite03_') or base.startswith('fortnite_05_'):group='video:nov2021'
            elif base.startswith('Screenshot-3'):group='video:Screenshot-platform'
            rows.append({'source':source['id'],'index':idx,'original':name,'base':base,'group_hint':group,
                         'force_train':forced_train,'pixel_sha256':pixelhash,'mirror_sha256':mirrorhash,
                         'image_sha256':hashlib.sha256(data).hexdigest(),'phash':[phash(im),phash(mirrored)],
                         'labels':sorted(set(labels)),'bytes':data})

# Keep one variant per RF source frame or exact/mirrored decoded image. The original export is unchanged.
seen_base={};seen_pixels={};dedup=[]
for r in rows:
    key=r['source']+':'+r['base']
    match=seen_base.get(key) or seen_pixels.get(r['pixel_sha256']) or seen_pixels.get(r['mirror_sha256'])
    if match is not None:
        excluded(r['source'],r['index'],r['original'],'duplicate_source_frame_or_pixels');continue
    seen_base[key]=r;seen_pixels[r['pixel_sha256']]=r;seen_pixels[r['mirror_sha256']]=r;dedup.append(r)
rows=dedup
# Prevent one creative video from dominating with no-opponent frames.
neg=sorted((r for r in rows if r['source']=='v2' and not r['labels']),key=lambda r:r['image_sha256'])
drop={r['image_sha256'] for r in neg[30:]}
for r in rows:
    if r['image_sha256'] in drop:excluded(r['source'],r['index'],r['original'],'cap_repetitive_background_frames')
rows=[r for r in rows if r['image_sha256'] not in drop]

# Group known videos and perceptually similar images, including flipped variants, BEFORE splitting.
parent=list(range(len(rows)))
def find(i):
    while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
    return i
def union(a,b):
    a=find(a);b=find(b)
    if a!=b:parent[b]=a
hints={}
for i,r in enumerate(rows):
    if r['group_hint'] in hints:union(i,hints[r['group_hint']])
    else:hints[r['group_hint']]=i
    for j in range(i):
        if min((a^b).bit_count() for a in r['phash'] for b in rows[j]['phash'])<=5:union(i,j)
groups=collections.defaultdict(list)
for i,r in enumerate(rows):groups[find(i)].append(r)
split_counts=collections.Counter();inventory=[]
for group_rows in groups.values():
    groupid=hashlib.sha256('|'.join(sorted(r['image_sha256'] for r in group_rows)).encode()).hexdigest()
    # Main video collections remain training-only. Independent remaining groups supply evaluation.
    bucket=int(groupid[:8],16)%100
    split='train' if any(r['force_train'] for r in group_rows) else ('test' if bucket<20 else 'valid' if bucket<40 else 'train')
    for r in group_rows:
        stem=r['source']+'-'+r['image_sha256'][:20]
        image=OUT/split/'images'/(stem+Path(r['original']).suffix.lower())
        label=OUT/split/'labels'/(stem+'.txt')
        image.parent.mkdir(parents=True,exist_ok=True);label.parent.mkdir(parents=True,exist_ok=True)
        image.write_bytes(r.pop('bytes'));label.write_text(''.join(' '.join(map(str,box))+'\n' for box in r['labels']))
        r.update(split=split,group=groupid,image=str(image.relative_to(OUT)),label=str(label.relative_to(OUT)))
        inventory.append(r);split_counts[split]+=1
assert all(split_counts[s]>=20 for s in ['train','valid','test']),split_counts
assert len({r['pixel_sha256'] for r in inventory})==len(inventory)
for field in ('group','pixel_sha256','base'):
    checks=collections.defaultdict(set)
    for r in inventory:checks[(r['source'],r[field])].add(r['split'])
    assert all(len(x)==1 for x in checks.values()),field
source_meta=[{k:v for k,v in s.items() if k!='map'} for s in sources]
cfg={'path':str(OUT),'train':'train/images','val':'valid/images','test':'test/images','nc':1,'names':['player'],
     'apollo_name':'Fortnite curated gameplay baseline v1','apollo_sources':source_meta}
(OUT/'data.yaml').write_text(yaml.safe_dump(cfg,sort_keys=False))
(ROOT/'curation-inventory.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in inventory))
(ROOT/'curation-exclusions.json').write_text(json.dumps(reject_log,indent=2))
stats={'input_images':1324,'retained':len(inventory),'splits':dict(split_counts),
       'source_images':dict(collections.Counter(r['source'] for r in inventory)),
       'boxes':sum(len(r['labels']) for r in inventory),'negative_images':sum(not r['labels'] for r in inventory),
       'excluded':dict(collections.Counter(r['reason'] for r in reject_log)),
       'split_groups':len(groups),'cross_split_exact_or_group_overlap':0,
       'near_duplicate_group_hamming_threshold':5,'preprocessing':'stretch',
       'class_mapping':{'fortnite-enemy-foc13:player':'player','fortnite-v2:Enemy':'player','fortnite-v2:Player':'ignore local player'},
       'limits':'All 1324 candidate images screened in contact sheets; no exhaustive bounding-box relabeling. Unknown original video ancestry and unlabelled teammate distinctions remain. Fresh gameplay validation required.'}
(ROOT/'curation-summary.json').write_text(json.dumps(stats,indent=2));print(json.dumps(stats,indent=2))
