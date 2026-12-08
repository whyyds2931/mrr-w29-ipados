from pathlib import Path
import concurrent.futures, hashlib, json, urllib.request
out=Path(__file__).parent/'a650-reference-review';out.mkdir(exist_ok=True)
requests={
 'old-description.rs':'https://raw.githubusercontent.com/steelbrain/metal2vulkan/555b13d57e09bff70996a88cff64f1275256d5cf/crates/metal2vulkan/src/device/description.rs',
 'old-derive.rs':'https://raw.githubusercontent.com/steelbrain/metal2vulkan/555b13d57e09bff70996a88cff64f1275256d5cf/crates/metal2vulkan/src/device/derive.rs',
 'core-git-tree.json':'https://api.github.com/repos/UniXNU/UniXNU/git/trees/62be7bc',
 'old-translator-tree.json':'https://api.github.com/repos/steelbrain/metal2vulkan/git/trees/555b13d57e09bff70996a88cff64f1275256d5cf?recursive=1',
 'old-plugin-tree.json':'https://api.github.com/repos/UniXNU/AdrenoMetal/git/trees/83b667824cb88c89473480cdf0c2c7276cd3ffc8?recursive=1',
 'old-runtime-create.rs':'https://raw.githubusercontent.com/steelbrain/metal2vulkan/555b13d57e09bff70996a88cff64f1275256d5cf/crates/metal2vulkan-runtime/src/device/create.rs',
 'old-runtime-capabilities.rs':'https://raw.githubusercontent.com/steelbrain/metal2vulkan/555b13d57e09bff70996a88cff64f1275256d5cf/crates/metal2vulkan-runtime/src/capabilities.rs',
 'old-bridge.rs':'https://raw.githubusercontent.com/UniXNU/AdrenoMetal/83b667824cb88c89473480cdf0c2c7276cd3ffc8/bridge/NativeMetalBridge.rs',
 'core-driver-tree.json':'https://api.github.com/repos/UniXNU/UniXNU/git/trees/f6d62516bdc2a118523579fc9aa87efac7b299fa',
}
def fetch(item):
    name,url=item
    try:
        if (out/name).exists():data=(out/name).read_bytes()
        else:
            req=urllib.request.Request(url,headers={'User-Agent':'MRR-A650-reference-review'})
            with urllib.request.urlopen(req,timeout=25) as r:data=r.read()
            (out/name).write_bytes(data)
        result=dict(name=name,url=url,bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
        if name.endswith('.rs'):
            lines=data.decode().splitlines()
            result['storage8_matches']=[f'{i+1}: {s}' for i,s in enumerate(lines) if 'StorageBuffer8BitAccess' in s or 'storage_buffer_8bit' in s]
        return result
    except Exception as e:return dict(name=name,url=url,error=str(e))
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool: results=list(pool.map(fetch,requests.items()))
(out/'retrieval.json').write_text(json.dumps(results,indent=2)+'\n')
print(json.dumps(results,indent=2))
