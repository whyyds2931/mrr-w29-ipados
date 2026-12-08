import concurrent.futures,hashlib,json,urllib.request
from pathlib import Path
out=Path('.scratch/pipa-reference');out.mkdir(exist_ok=True)
paths=['README.md','package/GpuProbe.cpp','package/GpuPowerBoard.h','drivers/Adreno650/NativeAdrenoHw.cpp','drivers/Adreno650/NativeAdrenoRing.cpp','scripts/build-adreno650.py','board.toml']
base='https://raw.githubusercontent.com/xVanTuring/UniXNU-pipa/main/'
def one(path):
 try:
  req=urllib.request.Request(base+path,headers={'User-Agent':'MRR-pipa-review'})
  with urllib.request.urlopen(req,timeout=25) as r:data=r.read()
  (out/path.replace('/','__')).write_bytes(data)
  return {'path':path,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
 except Exception as e:return {'path':path,'error':str(e)}
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:r=list(ex.map(one,paths))
(out/'index.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
