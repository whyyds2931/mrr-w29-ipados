"""Fetch pinned Metal dependencies into the current resolved MRR build tree."""
import json, os, subprocess
from pathlib import Path
CORE=Path('/home/whyyds/ipados-research/repos/UniXNU')
TREE=CORE/'out-r30-fresh/mrr-w29/ipados-17.7.11-21H461/mrr_w29/tree'
HOST=Path('/home/whyyds/ipados-research/metal-r34')
ENV={k:v for k,v in os.environ.items() if k.lower() not in ('http_proxy','https_proxy','all_proxy')}
def run(*args,cwd=None):
    print('+',*map(str,args),flush=True)
    subprocess.run(list(map(str,args)),cwd=cwd,env=ENV,check=True)
def fetch(path,url,ref,sparse=None):
    if path.exists():
        raise RuntimeError(f'Refusing to overwrite {path}')
    path.parent.mkdir(parents=True,exist_ok=True)
    run('git','init','-q',path)
    run('git','-C',path,'remote','add','origin',url)
    run('git','-C',path,'-c','http.proxy=','fetch','--depth=1','--filter=blob:none','origin',ref)
    if sparse:
        run('git','-C',path,'sparse-checkout','init','--cone')
        run('git','-C',path,'sparse-checkout','set',*sparse)
    run('git','-C',path,'-c','http.proxy=','checkout','--detach','FETCH_HEAD')
    return subprocess.check_output(['git','-C',str(path),'rev-parse','HEAD'],text=True).strip()
HOST.mkdir(exist_ok=True)
record={}
pins=json.loads((CORE/'scripts/data/gpu-metal-vulkan-inputs.json').read_text())
p=pins['translator']
record['metal2vulkan']=fetch(TREE/'.cache/gpu-reference/metal2vulkan',p['repository'],p['commit'])
record['sdk']=fetch(HOST/'ios-sdks','https://github.com/xybp888/iOS-SDKs.git','master',['iPhoneOS27.2.sdk'])
(HOST/'sources.json').write_text(json.dumps(record,indent=2)+'\n')
pins=json.loads((CORE/'scripts/data/adreno-compiler-inputs.json').read_text())
p=pins['mesa']
mesa=TREE/'.cache/mesa-work'
record['mesa']=fetch(mesa,p['mirror'],p['commit'],p['sparse_directories'])
for patch in pins['patches']:
    run('git','-C',mesa,'apply',CORE/patch)
(HOST/'sources.json').write_text(json.dumps(record,indent=2)+'\n')
print('Pinned sources ready',flush=True)
