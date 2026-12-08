import concurrent.futures, hashlib, json, urllib.request
from pathlib import Path
out=Path('.scratch/multi-reference-review'); out.mkdir(exist_ok=True)
projects={
 'gts7xlwifi':('UniXNU/UniXNU-gts7xlwifi',['README.md','porting.toml','board.toml','drivers/Adreno650/T970-GPU-FAULT-FREEZE.md']),
 'umi':('reAAAq/UniXNU-umi',['README.md','porting.toml','board.toml','docs/validation.json']),
 'cas':('ht94911/UniXNU-cas',['README.md','porting.toml','board.toml']),
 'pipa':('xVanTuring/UniXNU-pipa',['README.md','porting.toml','board.toml']),
 'sheng':('UniXNU/UniXNU-sheng',['README.md','porting.toml','board.toml']),
 'dby':('UniXNU/UniXNU-dby_w09',['README.md','porting.toml','board.toml']),
}
def one(item):
 name,(repo,files)=item; root=out/name;root.mkdir(exist_ok=True)
 rows=[]
 for path in files:
  url=f'https://raw.githubusercontent.com/{repo}/main/{path}'
  try:
   req=urllib.request.Request(url,headers={'User-Agent':'MRR-multi-reference-review'})
   with urllib.request.urlopen(req,timeout=20) as r:data=r.read()
   (root/path.replace('/','__')).write_bytes(data)
   text=data.decode('utf-8','replace')
   hits=[line.strip() for line in text.splitlines() if any(x.lower() in line.lower() for x in ['adreno','gpu','metal','turnip','sm8250','sm8550','gpu-addon','iommu','smmu'])]
   rows.append({'path':path,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'hits':hits[:80]})
  except Exception as e: rows.append({'path':path,'error':str(e)})
 (root/'summary.json').write_text(json.dumps({'repo':repo,'rows':rows},indent=2)+'\n')
 return name,rows
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool: results=dict(pool.map(one,projects.items()))
(Path(out/'index.json')).write_text(json.dumps(results,indent=2)+'\n')
for name,rows in results.items():
 print('\n###',name)
 for row in rows:
  print(row['path'],row.get('error',''),len(row.get('hits',[])))
  for h in row.get('hits',[])[:8]: print(' ',h[:220])
