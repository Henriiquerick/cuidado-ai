"""Read only DEX constructor and AndroidX version evidence; never dump APK strings."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

TARGETS = (
    'androidx/work/impl/WorkDatabase_Impl',
    'androidx/work/OverwritingInputMerger',
    'androidx/work/ArrayCreatingInputMerger',
)


def inspect(apk):
    tools = Path(os.environ['LOCALAPPDATA']) / 'Android/Sdk/build-tools'
    version = max((p for p in tools.iterdir() if re.fullmatch(r'\d+\.\d+\.\d+', p.name)),
                  key=lambda p: tuple(map(int, p.name.split('.'))))
    result = {'libraries': {}, 'classes': {name: {'present': False, 'public_noarg_constructor': False} for name in TARGETS}}
    with zipfile.ZipFile(apk) as archive, tempfile.TemporaryDirectory(prefix='risk-dex-audit-') as temporary:
        for name in archive.namelist():
            if name.endswith('.version') and ('androidx.work' in name or 'androidx.room' in name):
                result['libraries'][name] = archive.read(name).decode().strip()
            if not re.fullmatch(r'classes\d*\.dex', name):
                continue
            path = Path(temporary) / name
            path.write_bytes(archive.read(name))
            dumped = subprocess.run([str(version / 'dexdump.exe'), str(path)], capture_output=True, timeout=120)
            if dumped.returncode:
                raise ValueError('DEX_INSPECTION_FAILED')
            for block in re.split(r'(?m)^Class #', dumped.stdout.decode('utf-8', errors='replace')):
                descriptor = re.search(r"Class descriptor\s*:\s*'L([^']+);'", block)
                if not descriptor or descriptor[1] not in TARGETS:
                    continue
                # Method details, not references in instructions or strings.
                constructors = re.findall(
                    r"name\s*:\s*'<init>'\s+type\s*:\s*'\(\)V'\s+access\s*:\s*[^\n]*PUBLIC[^\n]*", block)
                result['classes'][descriptor[1]] = {'present': True, 'public_noarg_constructor': bool(constructors)}
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('apk', type=Path)
    parser.add_argument('--require-constructors', action='store_true')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    evidence = inspect(args.apk)
    if args.output:
        args.output.write_text(json.dumps(evidence, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(evidence))
    if args.require_constructors and not all(row['public_noarg_constructor'] for row in evidence['classes'].values()):
        raise SystemExit('REQUIRED_CONSTRUCTORS_MISSING')
