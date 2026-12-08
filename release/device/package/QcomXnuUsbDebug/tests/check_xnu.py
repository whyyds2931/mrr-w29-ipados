#!/usr/bin/env python3
"""Verify generic patches on immutable XNU source copies; never edit --xnu.

Compile enabled/disabled output and worker units with their actual records.
Exercise patch lifecycle/conflict handling in a tiny independent Git fixture.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location('qud_' + name, ROOT / 'scripts' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(argv, cwd=None):
    return subprocess.check_output([str(a) for a in argv], cwd=cwd, stderr=subprocess.STDOUT)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--xnu', type=Path, required=True)
    p.add_argument('--records', type=Path, required=True, help='target architecture build directory')
    p.add_argument('--archive', type=Path, required=True)
    p.add_argument('--nm', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--profile', choices=('darwin22', 'darwin23'), default='darwin22')
    p.add_argument('--prerequisite-patch', type=Path, action='append', default=[],
                   help='explicit production prerequisite; applied only to fixture translation units')
    p.add_argument('--prerequisite-unit', action='append', default=[],
                   help='limit prerequisite application to a named translation unit; recorded in report')
    a = p.parse_args()
    out = a.output.resolve()
    if ROOT == out or ROOT in out.parents or not any(s in ('tmp', '.cache') for s in out.parts):
        p.error('new output must be outside module source under tmp/ or .cache/')
    patches = load('xnu_patches')
    build = load('build')
    config, series = patches.patch_set(a.profile)
    prerequisite_units = a.prerequisite_unit or list(config['translation_units'])
    if any(name not in config['translation_units'] for name in prerequisite_units):
        p.error('prerequisite unit must be a profile translation unit')
    revision = run(['git', '-C', a.xnu.resolve(), 'rev-parse', 'HEAD']).decode().strip()
    if revision != config['xnu_revision']:
        p.error('unsupported XNU revision')
    out.mkdir(parents=True, exist_ok=False)
    tree = out / 'source'
    before = {}
    for name in config['translation_units']:
        content = run(['git', '-C', a.xnu.resolve(), 'show', revision + ':' + name])
        target = tree / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    # Device profiles can depend on earlier production patches. Keep the pinned
    # upstream revision check, apply those exact inputs to the isolated fixture,
    # and audit their hashes. Never take arbitrary modified source as the base.
    run(['git', 'init', '-q'], tree)
    prerequisites = {}
    for prerequisite in a.prerequisite_patch:
        patch = prerequisite.resolve(strict=True)
        include = ['--include=' + name for name in prerequisite_units]
        run(['git', 'apply', '--check', *include, patch], tree)
        run(['git', 'apply', *include, patch], tree)
        prerequisites[str(patch)] = hashlib.sha256(patch.read_bytes()).hexdigest()
    for name in config['translation_units']:
        before[name] = hashlib.sha256((tree / name).read_bytes()).hexdigest()
    # Independent fixture's commit has different identity; test lifecycle by
    # temporarily binding only the in-memory config, not the shipped pin.
    run(['git', 'init', '-q'], tree)
    run(['git', 'add', '.'], tree)
    run(['git', '-c', 'user.name=QUD check', '-c', 'user.email=qud@example.invalid',
         '-c', 'commit.gpgsign=false', 'commit', '-qm', 'immutable source fixture'], tree)
    fixture_revision = run(['git', 'rev-parse', 'HEAD'], tree).decode().strip()
    fixture_config = dict(config, xnu_revision=fixture_revision)
    patches.patch_set = lambda profile: (fixture_config, series)
    checks = {}
    def expect_error(label, action):
        try:
            patches.operate(tree, a.profile, action)
        except ValueError:
            checks[label] = 'correctly refused'
        else:
            raise RuntimeError(label + ' unexpectedly accepted')
    expect_error('reverse-unapplied', 'reverse')
    checks['check-clean'] = patches.operate(tree, a.profile, 'check')['state_before']
    patches.operate(tree, a.profile, 'apply')
    expect_error('double-apply', 'apply')
    checks['status-applied'] = patches.operate(tree, a.profile, 'status')['state_before']
    # Audit all generic hook references resolve to the actual new archive.
    nm = a.nm.resolve()
    def symbols(args):
        return {s.split()[-1] for s in run([nm, *args]).decode().splitlines()
                if s.strip() and not s.endswith(':')}
    exports = symbols(['--defined-only', '--extern-only', a.archive.resolve()])
    for name in config['translation_units']:
        stem = Path(name).stem
        candidates = list(a.records.resolve().glob('**/' + stem + '.o.json'))
        if len(candidates) != 1:
            raise ValueError('missing/ambiguous compile record for ' + name)
        record = json.loads(candidates[0].read_text().rstrip().rstrip(','))
        flags, cwd = build.compile_flags(record)
        # Prove generic integration works without any legacy device macro.
        for enabled in (0, 1):
            obj = out / (stem + '-' + str(enabled) + '.o')
            args = flags + ['-UXNU_SOCRATES_USB_LOG', '-UXNU_SOCRATES_FB_CAPTURE',
                            '-UXNU_QCOM_USB_DEBUG', '-DXNU_QCOM_USB_DEBUG=' + str(enabled),
                            '-I' + str(ROOT / 'include'), '-Wno-reserved-identifier',
                            '-Wno-pre-c11-compat', '-c', str(tree / name), '-o', str(obj)]
            with (out / (obj.stem + '.log')).open('wb') as log:
                subprocess.run(args, cwd=cwd, stdout=log, stderr=subprocess.STDOUT, check=True)
            imports = symbols(['--undefined-only', obj])
            hooks = {s for s in imports if s.startswith('_qcom_usb_debug_')}
            if enabled and name != 'osfmk/console/serial_general.c' and not hooks:
                raise RuntimeError('enabled unit has no generic hooks: ' + name)
            if not enabled and hooks:
                raise RuntimeError('disabled unit imports USB hooks: ' + name)
            if not hooks <= exports or any('socrates' in s.lower() for s in imports):
                raise RuntimeError('unresolved or device-specific imports: ' + name)
            checks[name + ':enabled=' + str(enabled)] = sorted(hooks)
    patches.operate(tree, a.profile, 'reverse')
    for name, digest in before.items():
        if hashlib.sha256((tree / name).read_bytes()).hexdigest() != digest:
            raise RuntimeError('reverse did not restore source: ' + name)
    checks['roundtrip-source-hashes'] = 'exact match'
    # Corrupt one insertion anchor; all-patches precheck must leave other files alone.
    target = tree / 'pexpert/arm/pe_kprintf.c'
    target.write_text(target.read_text().replace('static void serial_putc_crlf(char c);', '/* changed anchor */'))
    snapshot = {n: (tree / n).read_bytes() for n in before}
    expect_error('conflicting-apply', 'apply')
    assert all((tree / n).read_bytes() == content for n, content in snapshot.items())
    checks['conflict-preserves-all-files'] = 'exact match'
    # The shipped version pin must also refuse the fixture's unrelated commit.
    patches.patch_set = lambda profile: (config, series)
    expect_error('unsupported-revision', 'check')
    report = {'xnu_revision': revision, 'profile': a.profile, 'hardware_verified': False, 'kernel_linked': False,
              'prerequisite_sha256': prerequisites,
              'prerequisite_units': prerequisite_units,
              'patch_sha256': {s.name: hashlib.sha256(s.read_bytes()).hexdigest() for s in series},
              'checks': checks}
    (out / 'xnu-check-report.json').write_text(json.dumps(report, indent=2) + '\n')
    print('Passed', len(checks), 'XNU integration checks:', out / 'xnu-check-report.json')


if __name__ == '__main__':
    main()
