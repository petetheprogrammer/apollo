"""Build a separately audited Fortnite experiment without modifying source archives."""
import collections, datetime, hashlib, io, json, re, shutil, sys, zipfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps
import yaml

ROOT=Path(__file__).resolve().parent
AUDIT=ROOT/'expansion-audit'
OUT=ROOT/'expanded-v2'
sources={s:json.loads((AUDIT/(s+'-stats.json')).read_text()) for s in ('trainer3891','lord25k','frames9933')}
reject=[]
def exclude(r,reason):
    reject.append({'source':r['id'],'index':r['index'],'file':r['file'],'reason':reason})

rows=[]
for source,meta in sources.items():
    raw=json.loads((AUDIT/(source+'-index.json')).read_text())
    candidates=[]
    for r in raw:
        b=r['base'];reason=None
        if r['errors']:reason='invalid_or_unsupported_annotations'
        elif source=='frames9933' and not b.startswith('frame_'):reason='exclude_mixed_promotional_rotated_sources'
        elif source=='lord25k':
            if re.fullmatch(r'\d{1,5}_(?:jpg|png)',b,re.I):reason='isolated_skin_catalog'
            elif b.lower().startswith(('bandicam','schermopname')):reason='inconsistent_self_body_head_labels'
            elif '20230219' in b or '2023-02-19' in b:reason='known_menu_source'
            elif re.search(r'(?:^top-|skin-|skins-|wallpaper|evergreens|^images|^download|promotional)',b,re.I):reason='promotional_source_name'
        if reason:exclude(r,reason);continue
        original=r['labels']
        if source=='trainer3891':r['labels']=[box for box in original if box[0]==0]
        if any(box[0]!=0 for box in r['labels']):raise ValueError('Unreviewed class ID')
        r['archive']=meta['archive'];r['ignored_team_boxes']=len(original)-len(r['labels'])
        candidates.append(r)
    # One exported view per original filename. Prefer views with fewer rotation borders.
    grouped=collections.defaultdict(list)
    for r in candidates:grouped[r['base']].append(r)
    for variants in grouped.values():
        variants.sort(key=lambda r:(r.get('black_corner_fraction',0),r['file'].count('.rf.'),r['bytes_sha256']))
        rows.append(variants[0])
        for r in variants[1:]:exclude(r,'additional_export_variant_same_source_frame')

# Include the previously reviewed baseline, preserving its original image bytes.
for line in (ROOT/'curation-inventory.jsonl').read_text().splitlines():
    old=json.loads(line)
    rows.append({'id':'baseline','index':old['index'],'file':old['original'],'base':old['base'],
                 'labels':old['labels'],'pixel_sha256':old['pixel_sha256'],'bytes_sha256':old['image_sha256'],
                 'phash':old['phash'],'local_image':str(ROOT/'curated-v1'/old['image']),
                 'prior_split':old['split'],'prior_group':old['group'],'prior_source':old['source']})

# Prefer the fully screened baseline when the same decoded pixels appear elsewhere.
priority={'baseline':0,'trainer3891':1,'lord25k':2,'frames9933':3}
rows.sort(key=lambda r:(priority[r['id']],r['bytes_sha256']))
seen={};kept=[]
for r in rows:
    key=r['pixel_sha256']
    if key in seen:exclude(r,'duplicate_decoded_pixels');continue
    seen[key]=r;kept.append(r)
rows=kept

manual_path=AUDIT/'expanded-review-exclusions.json'
manual=json.loads(manual_path.read_text()) if manual_path.exists() else {}
kept=[]
for r in rows:
    reason=manual.get(r['id']+':'+str(r['index']))
    if reason:exclude(r,reason)
    else:kept.append(r)
rows=kept

def group_hint(r):
    b=r['base'];s=r['id']
    if s=='baseline':return 'baseline:'+r['prior_group']
    if s=='frames9933':return 'video:frames9933'
    if s=='trainer3891':
        m=re.match(r'(\d{13})',b)
        if m:
            return 'trainer-day:'+datetime.datetime.fromtimestamp(int(m[1])/1000,datetime.timezone.utc).strftime('%Y%m%d')
    m=re.match(r'(20\d{6})_\d{6}',b)
    if m:return 'video-day:'+m[1]
    m=re.match(r'screenshot_(\d{10})(?:\D|$)',b,re.I)
    if m:return 'screenshot-day:'+datetime.datetime.fromtimestamp(int(m[1]),datetime.timezone.utc).strftime('%Y%m%d')
    m=re.match(r'(-?\d{2}-\d{2}-\d{2})_',b)
    if m:return 'video-day:'+m[1]
    m=re.match(r'(20\d{2}-\d{2}-\d{2}-\d{2}-\d{2}-\d{2})',b)
    if m:return 'video:'+m[1]
    if b.lower().startswith(('fortnite_05_','fortnite03_','fortnite01_')):return 'video:nov2021'
    if b.lower().startswith('fortnitescreenshot'):return 'video:fortnitescreenshot'
    if b.lower().startswith('vid_'):return 'video:vid'
    if b.lower().startswith('frame_'):return 'video:'+s+':frames'
    if '_mp4' in b:return 'video:'+b.split('_mp4')[0]
    return s+':'+b

for r in rows:r['group_hint']=group_hint(r)
(AUDIT/'expanded-candidates.json').write_text(json.dumps(rows))
print('Selected source frames before near-duplicate audit:',dict(collections.Counter(r['id'] for r in rows)),flush=True)

if '--finalize' not in sys.argv:
    # Stratified visual sample after filtering, including each retained source and file family.
    import random
    rng=random.Random(62)
    archives={s:zipfile.ZipFile(m['archive']) for s,m in sources.items()}
    for source in sources:
        subset=[r for r in rows if r['id']==source]
        if not subset:continue
        samples=rng.sample(subset,min(192 if source=='lord25k' else 96,len(subset)))
        for page in range((len(samples)+47)//48):
            sheet=Image.new('RGB',(1536,1760),'#17202a');d=ImageDraw.Draw(sheet)
            for j,r in enumerate(samples[page*48:(page+1)*48]):
                im=Image.open(io.BytesIO(archives[source].read(r['file']))).convert('RGB');im=ImageOps.contain(im,(252,188));w,h=im.size;p=ImageDraw.Draw(im)
                for c,x,y,bw,bh in r['labels']:p.rectangle(((x-bw/2)*w,(y-bh/2)*h,(x+bw/2)*w,(y+bh/2)*h),outline='lime',width=2)
                x=j%6*256;y=j//6*220;sheet.paste(im,(x,y));d.text((x+2,y+190),str(r['index'])+' '+r['base'][:23],fill='white')
            sheet.save(AUDIT/f'selected-{source}-{page+1}.jpg')
    for z in archives.values():z.close()
    print('Review sheets prepared; no training started.');sys.exit(0)

assert not OUT.exists(),'Never overwrite a prepared experiment'
assert shutil.disk_usage(ROOT).free>8*1024**3,'Insufficient working space'
# Cluster source families and pHash neighbors before allocating splits.
parent=list(range(len(rows)))
def find(a):
    while parent[a]!=a:parent[a]=parent[parent[a]];a=parent[a]
    return a
def union(a,b):
    a=find(a);b=find(b)
    if a!=b:parent[b]=a
hint_seen={};base_seen={};hash_buckets=collections.defaultdict(list);same_hash={};near_pairs=0
chunks=[(0,11),(11,11),(22,11),(33,11),(44,10),(54,10)]
for i,r in enumerate(rows):
    for table,key in ((hint_seen,r['group_hint']),(base_seen,r['base'] if not r['base'].lower().startswith(('frame_','vid_')) else r['id']+':'+r['base'])):
        if key in table:union(i,table[key])
        else:table[key]=i
    for h in r['phash']:
        if h in same_hash:union(i,same_hash[h]);continue
        matches=set()
        for k,(shift,width) in enumerate(chunks):matches.update(hash_buckets[(k,(h>>shift)&((1<<width)-1))])
        for j,other in matches:
            if (h^other).bit_count()<=5:union(i,j);near_pairs+=1
        same_hash[h]=i
        for k,(shift,width) in enumerate(chunks):hash_buckets[(k,(h>>shift)&((1<<width)-1))].append((i,h))
    if i%5000==0:print('Grouped',i,'/',len(rows),flush=True)
groups=collections.defaultdict(list)
for i,r in enumerate(rows):groups[find(i)].append(r)

plan=[];planned_counts=collections.Counter()
for members in groups.values():
    hints=sorted({r['group_hint'] for r in members});gid=hashlib.sha256('|'.join(hints).encode()).hexdigest()
    prior={r['prior_split'] for r in members if r['id']=='baseline'}
    # Preserve old holdouts where possible. If new links connect old splits, whole cluster is held out.
    if 'test' in prior:split='test'
    elif 'valid' in prior:split='valid'
    elif prior:split='train'
    else:
        bucket=int(gid[:8],16)%100
        split='test' if bucket<10 else 'valid' if bucket<22 else 'train'
    # The densely sampled older frame video is a training source, except when linked to an old holdout.
    if not prior and any(r['id']=='frames9933' for r in members):split='train'
    plan.append((members,gid,split));planned_counts[split]+=len(members)
print('Planned grouped splits:',dict(planned_counts),flush=True)
print('Largest source clusters:',sorted((len(v) for v in groups.values()),reverse=True)[:12],flush=True)
assert all(planned_counts[s]>=100 for s in ('train','valid','test')),planned_counts
assert planned_counts['train']>=len(rows)*.5,planned_counts

archives={s:zipfile.ZipFile(m['archive']) for s,m in sources.items()}
inventory=[];split_counts=collections.Counter();group_counts=collections.Counter()
for members,gid,split in plan:
    group_counts[split]+=1
    for r in members:
        filename=r['id']+'-'+r['bytes_sha256'][:24]+'.jpg'
        dst=OUT/split/'images'/filename;lab=OUT/split/'labels'/(Path(filename).stem+'.txt')
        dst.parent.mkdir(parents=True,exist_ok=True);lab.parent.mkdir(parents=True,exist_ok=True)
        if r.get('local_image'):shutil.copyfile(r['local_image'],dst)
        else:dst.write_bytes(archives[r['id']].read(r['file']))
        # Supported image extensions in these archives are JPEG/PNG; retain actual extension.
        actual=Path(r.get('local_image',r['file'])).suffix.lower()
        if actual!='.jpg':new=dst.with_suffix(actual);dst.rename(new);dst=new
        lab.write_text(''.join(' '.join(map(str,b))+'\n' for b in sorted(set(map(tuple,r['labels'])))))
        r.update(split=split,group=gid,image=str(dst.relative_to(OUT)),label=str(lab.relative_to(OUT)))
        inventory.append(r);split_counts[split]+=1
for z in archives.values():z.close()
assert all(split_counts[s]>=100 for s in ('train','valid','test')),split_counts
assert split_counts['train']>=len(rows)*.5,split_counts
for field in ('group','pixel_sha256','group_hint'):
    check=collections.defaultdict(set)
    for r in inventory:check[r[field]].add(r['split'])
    assert all(len(x)==1 for x in check.values()),field
metadata=[dict(m['source'],archive_sha256=m['sha256'],changes='Gameplay selection, one export per source filename, duplicate filtering, mapped target labels and grouped splits.') for m in sources.values()]
baseline_meta=yaml.safe_load((ROOT/'curated-v1/data.yaml').read_text())['apollo_sources']
metadata+=baseline_meta
cfg={'path':str(OUT),'train':'train/images','val':'valid/images','test':'test/images','nc':1,'names':['player'],
     'apollo_name':'Fortnite expanded gameplay v2','apollo_sources':metadata}
(OUT/'data.yaml').write_text(yaml.safe_dump(cfg,sort_keys=False))
(OUT/'inventory.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in inventory))
(OUT/'exclusions.json').write_text(json.dumps(reject,indent=2))
summary={'images':len(rows),'splits':dict(split_counts),'groups':dict(group_counts),
         'sources':dict(collections.Counter(r['id'] for r in rows)),
         'boxes':sum(len(r['labels']) for r in rows),'negative_images':sum(not r['labels'] for r in rows),
         'excluded':dict(collections.Counter(r['reason'] for r in reject)),
         'near_neighbor_pairs_grouped':near_pairs,'cross_split_group_or_exact_overlap':0,
         'limits':'Source-file and pixel duplicates removed; perceptual neighbors grouped, not all removed. Sampled visual review only; unknown ancestry and mislabeled/omitted targets can remain. No reliable team classification claim. Non-square source views may include prior preprocessing. Fresh gameplay evaluation required.',
         'rejected_source':'personal2566: sampled inconsistent local-avatar annotations; originals retained'}
(OUT/'preparation-summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2),flush=True)
