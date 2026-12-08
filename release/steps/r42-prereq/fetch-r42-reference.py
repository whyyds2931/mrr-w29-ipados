"""Retrieve exact historical source archives, independently of the active build."""
from pathlib import Path
import concurrent.futures
import hashlib
import json
import urllib.request

out = Path(__file__).parent / 'r42-reference-inputs'
out.mkdir(exist_ok=True)
sources = {
    'core': ('UniXNU/UniXNU', '62be7bc54266f0a731796ee71395963abccc0687'),
    'runtime': ('steelbrain/metal2vulkan', '555b13d57e09bff70996a88cff64f1275256d5cf'),
}

def fetch(item):
    name, (repo, revision) = item
    url = f'https://codeload.github.com/{repo}/tar.gz/{revision}'
    path = out / (name + '.tar.gz')
    if not path.exists():
        request = urllib.request.Request(url, headers={'User-Agent': 'MRR-reference-build'})
        with urllib.request.urlopen(request, timeout=90) as response:
            data = response.read()
        path.write_bytes(data)
    data = path.read_bytes()
    return dict(name=name, repository=repo, revision=revision, url=url,
                bytes=len(data), sha256=hashlib.sha256(data).hexdigest())

with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    records = list(pool.map(fetch, sources.items()))
(out / 'retrieval.json').write_text(json.dumps(records, indent=2) + '\n')
print(json.dumps(records, indent=2), flush=True)
