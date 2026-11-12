"""Audit the constructor-only hotfix against the approved consolidated release."""
import hashlib
import json
from pathlib import Path
import re
import zipfile

from cloud_common import ROOT, LOCAL
from audit_preview_apk import audit as base_audit
import audit_sprint294
from inspect_workmanager_apk import inspect
from probe_remote_auth import public_config

RELEASE = LOCAL / 'r8-hotfix'
APK = RELEASE / 'cuidado-ai-r8-hotfix-preview.apk'


def audit():
    status = json.loads((RELEASE / 'build-status.json').read_text())
    if status['status'] != 'FINISHED' or not all(status['phases'][key] for key in ('r8_task_seen', 'gradle_success')):
        raise ValueError('SUCCESSFUL_R8_BUILD_REQUIRED')
    expected = json.loads((RELEASE / 'build-attempt.json').read_text())['source_sha256']
    if any(hashlib.sha256((ROOT / p).read_bytes()).hexdigest() != h for p, h in expected.items()):
        raise ValueError('SOURCE_CHANGED_SINCE_SUBMISSION')
    constructors = inspect(APK)
    if not all(row['present'] and row['public_noarg_constructor'] for row in constructors['classes'].values()):
        raise ValueError('REQUIRED_CONSTRUCTORS_MISSING')
    baseline = json.loads((RELEASE / 'baseline-dex.json').read_text())
    if constructors['libraries'] != baseline['libraries']:
        raise ValueError('WORKMANAGER_ROOM_VERSIONS_CHANGED')
    previous = LOCAL / 'preview-apk-audit.json'
    saved = previous.read_bytes()
    try:
        base_audit(APK)
        evidence = json.loads(previous.read_text())
    finally:
        previous.write_bytes(saved)
    url, key = public_config()  # Only local public configuration; no Auth/DB call.
    with zipfile.ZipFile(APK) as archive, zipfile.ZipFile(LOCAL / 'sprint294/cuidado-ai-sprint294-preview.apk') as old:
        bundle = archive.read('assets/index.android.bundle')
        if bundle != old.read('assets/index.android.bundle'):
            raise ValueError('JAVASCRIPT_BUNDLE_CHANGED_REVIEW_REQUIRED')
        if url.encode() not in bundle or key.encode() not in bundle:
            raise ValueError('PUBLIC_AUTH_CONFIG_CHANGED')
        audit_sprint294.RELEASE = RELEASE
        audit_sprint294.verify_sdk_key_prefix(bundle)
        for name in archive.namelist():
            if name.endswith('/'):
                continue
            if Path(name).name.startswith('.env'):
                raise ValueError('ENV_FILE_IN_APK')
            data = archive.read(name)
            if name != 'assets/index.android.bundle' and b'sb_secret_' in data:
                raise ValueError('PRIVILEGED_KEY_MARKER')
            if re.search(rb'eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}', data):
                raise ValueError('JWT_LITERAL_IN_APK')
    evidence.update(build_id=status['id'], r8_verified=True, constructors=constructors,
                    javascript_bundle_identical=True, public_auth_config_preserved=True,
                    source_matches_submission=True)
    (RELEASE / 'apk-audit.json').write_text(json.dumps(evidence, indent=2) + '\n')
    print(json.dumps(evidence))


if __name__ == '__main__':
    try:
        audit()
    except Exception as error:
        print(json.dumps({'status': 'STOP', 'exception_class': type(error).__name__,
                          'code': str(error) if isinstance(error, ValueError) else 'APK_AUDIT_FAILED'}))
        raise SystemExit(1)
