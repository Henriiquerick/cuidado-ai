"""One authorized Preview after human legacy validation; no automatic build retry."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import zipfile

from cloud_common import ROOT
from publish_feedback_compatibility import RELEASE, load, save


def eas(args, timeout=600):
    env = os.environ.copy()
    for name in ('RISK_ALPHA_ADMIN_DSN', 'RISK_DATABASE_URL', 'RISK_READER_DATABASE_URL', 'FEEDBACK_DATABASE_URL'):
        env.pop(name, None)
    result = subprocess.run(['npx.cmd', '--yes', 'eas-cli@latest', *args], cwd=ROOT / 'mobile',
                            env=env, capture_output=True, timeout=timeout)
    if result.returncode:
        raise ValueError('EAS_COMMAND_FAILED_' + args[0].replace(':', '_'))
    return json.loads(result.stdout.decode('utf-8'))


def summary(build):
    return {k: build.get(k) for k in ('id', 'status', 'platform', 'buildProfile', 'distribution',
        'appVersion', 'appBuildVersion', 'sdkVersion', 'createdAt', 'completedAt')}


def submit():
    approval = load('legacy-physical-validation.json')
    if approval.get('result') != 'DEVICE_ASSESSMENT_FEEDBACK_PASSED':
        raise ValueError('LEGACY_PHYSICAL_VALIDATION_REQUIRED')
    load('log-verification.json')
    if (RELEASE / 'preview-build-attempt.json').exists():
        raise ValueError('PREVIEW_ALREADY_ATTEMPTED_NO_RETRY_AUTHORIZED')
    app = json.loads((ROOT / 'mobile/app.json').read_text(encoding='utf-8'))['expo']
    profile = json.loads((ROOT / 'mobile/eas.json').read_text())['build']['preview']
    if app['android']['package'] != 'com.cuidadoai.app' or profile['environment'] != 'preview' or profile.get('developmentClient'):
        raise ValueError('PREVIEW_CONFIGURATION_CHANGED')
    paths = list((ROOT / 'mobile/src').rglob('*.ts')) + list((ROOT / 'mobile/src').rglob('*.tsx'))
    hashes = {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    with (RELEASE / 'preview-build-attempt.json').open('x', encoding='utf-8') as f:
        json.dump({'attempted_at': datetime.now(timezone.utc).isoformat(), 'authorized_builds': 1,
                   'automatic_retry_allowed': False, 'mobile_source_hashes': hashes}, f, indent=2)
    result = eas(['build', '--platform', 'android', '--profile', 'preview', '--non-interactive',
                  '--freeze-credentials', '--no-wait', '--json', '--message', 'Sprint 2.7 Alpha UX and compatible feedback v2'])
    if not isinstance(result, list) or len(result) != 1:
        raise ValueError('UNEXPECTED_BUILD_SUBMISSION_RESULT')
    evidence = summary(result[0])
    save('preview-build-submission.json', evidence)
    print(json.dumps(evidence))


def status():
    build = eas(['build:view', load('preview-build-submission.json')['id'], '--json'])
    evidence = summary(build)
    save('preview-build-status.json', evidence)
    print(json.dumps(evidence))


def download():
    current = load('preview-build-status.json')
    if current['status'] != 'FINISHED':
        raise ValueError('PREVIEW_NOT_FINISHED')
    result = eas(['build:download', '--build-id', current['id'], '--json', '--non-interactive'])
    def strings(value):
        if isinstance(value, str):
            yield value
        elif isinstance(value, dict):
            for child in value.values():
                yield from strings(child)
        elif isinstance(value, list):
            for child in value:
                yield from strings(child)
    paths = {Path(s) for s in strings(result) if s.lower().endswith('.apk') and '://' not in s and Path(s).is_file()}
    if len(paths) != 1:
        raise ValueError('DOWNLOADED_APK_NOT_UNIQUE')
    target = RELEASE / 'cuidado-ai-sprint27-preview.apk'
    shutil.copyfile(paths.pop(), target)
    save('preview-download.json', {'build_id': current['id'], 'apk_bytes': target.stat().st_size,
                                  'apk_sha256': hashlib.sha256(target.read_bytes()).hexdigest()})
    print(json.dumps(load('preview-download.json')))


def audit():
    from audit_preview_apk import audit as audit_base
    apk = RELEASE / 'cuidado-ai-sprint27-preview.apk'
    expected = load('preview-build-attempt.json')['mobile_source_hashes']
    if any(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != value for name,value in expected.items()):
        raise ValueError('MOBILE_SOURCE_CHANGED_SINCE_SUBMISSION')
    # Preserve the prior release audit while the reusable auditor runs.
    previous_path = RELEASE.parent / 'preview-apk-audit.json'
    previous = previous_path.read_bytes() if previous_path.exists() else None
    try:
        audit_base(apk)
        evidence = json.loads(previous_path.read_text())
    finally:
        if previous is not None:
            previous_path.write_bytes(previous)
    with zipfile.ZipFile(apk) as archive:
        bundle = archive.read('assets/index.android.bundle')
    markers = ['taxonomy_version', 'EASY_TO_UNDERSTAND', 'GUIDANCE_USEFUL', 'MAP_HELPFUL',
               'ENOUGH_DETAIL', 'HELPED_DECISION', 'DID_NOT_UNDERSTAND', 'DATA_SEEMS_WRONG',
               'WANTED_MORE_DETAIL', 'MAP_NOT_HELPFUL', 'GUIDANCE_NOT_USEFUL',
               'Como se cuidar agora', 'O que isso significa?', 'Comentário opcional',
               'Obrigado! Seu feedback ajuda a melhorar o Cuidado Aí.']
    if any(not any(marker.encode(enc) in bundle for enc in ('utf-8', 'utf-16le')) for marker in markers):
        raise ValueError('SPRINT27_BUNDLE_CONTENT_MISSING')
    if evidence['apk_sha256'] != load('preview-download.json')['apk_sha256']:
        raise ValueError('APK_DOWNLOAD_HASH_MISMATCH')
    evidence.update({'build_id': load('preview-build-submission.json')['id'], 'sprint27_bundle_markers_verified': True,
                     'mobile_source_unchanged': True})
    save('preview-apk-audit.json', evidence)
    print(json.dumps(evidence))


def install():
    audit = load('preview-apk-audit.json')
    apk = RELEASE / 'cuidado-ai-sprint27-preview.apk'
    if hashlib.sha256(apk.read_bytes()).hexdigest() != audit['apk_sha256']:
        raise ValueError('APK_CHANGED_AFTER_AUDIT')
    adb = Path(os.environ['LOCALAPPDATA']) / 'Android/Sdk/platform-tools/adb.exe'
    def run(*args):
        result = subprocess.run([str(adb), *args], capture_output=True, timeout=180)
        if result.returncode:
            raise ValueError('ADB_OPERATION_FAILED')
        return result.stdout.decode('utf-8', errors='replace')
    devices = [line for line in run('devices').splitlines() if line.endswith('\tdevice')]
    if len(devices) != 1:
        raise ValueError('EXACTLY_ONE_AUTHORIZED_DEVICE_REQUIRED')
    if 'Success' not in run('-d', 'install', '-r', str(apk)):
        raise ValueError('APK_INSTALL_NOT_CONFIRMED')
    installed = [line.removeprefix('package:') for line in run('-d', 'shell', 'pm', 'path', 'com.cuidadoai.app').splitlines() if line.endswith('/base.apk')]
    if len(installed) != 1:
        raise ValueError('INSTALLED_APK_NOT_UNIQUE')
    actual_hash = run('-d', 'shell', 'sha256sum', installed[0]).split()[0]
    if actual_hash != audit['apk_sha256']:
        raise ValueError('INSTALLED_APK_HASH_MISMATCH')
    launch = run('-d', 'shell', 'am', 'start', '-W', '-n', 'com.cuidadoai.app/.MainActivity')
    if 'Status: ok' not in launch:
        raise ValueError('APP_LAUNCH_NOT_CONFIRMED')
    evidence = {'installed_at': datetime.now(timezone.utc).isoformat(), 'build_id': audit['build_id'],
        'package': audit['package'], 'apk_sha256': actual_hash, 'installed_hash_matches_audited_apk': True,
        'launch_status': 'ok', 'app_data_not_cleared': True, 'permissions_not_auto_granted': True,
        'standalone_physical_validation': 'PENDING'}
    save('preview-installation.json', evidence)
    print(json.dumps(evidence))


if __name__ == '__main__':
    operations = {'submit': submit, 'status': status, 'download': download, 'audit': audit, 'install': install}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=list(operations))
    args = parser.parse_args()
    try:
        operations[args.operation]()
    except Exception as error:
        print(json.dumps({'status': 'PREVIEW_STAGE_FAILED', 'operation': args.operation, 'class': type(error).__name__,
                          'code': str(error) if isinstance(error, ValueError) else 'LOCAL_OR_PROVIDER_ERROR'}))
        raise SystemExit(1)
