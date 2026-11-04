"""Audit a release APK without emitting native API keys or certificate subjects."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import zipfile

from cloud_common import LOCAL, ROOT, record

EXPECTED_SHA1 = '8FCE907EEDB5016C330823113617AB88B3BBF238'


def android_metadata(apk, tools, env):
    def run(tool, *args):
        result = subprocess.run([str(tools / tool), *args], capture_output=True, env=env, timeout=120)
        if result.returncode:
            raise ValueError('ANDROID_AUDIT_TOOL_FAILED')
        return result.stdout.decode('utf-8', errors='replace')
    signer = run('apksigner.bat', 'verify', '--print-certs', str(apk))
    fingerprint = re.search(r'certificate SHA-1 digest: ([0-9a-fA-F]+)', signer)
    if fingerprint is None:
        raise ValueError('APK_SIGNER_MISSING')
    badging = run('aapt.exe', 'dump', 'badging', str(apk))
    package = re.search(r"package: name='([^']+)'", badging)
    launcher = re.search(r"launchable-activity: name='([^']+)'", badging)
    manifest = run('aapt.exe', 'dump', 'xmltree', str(apk), 'AndroidManifest.xml')
    key = None
    for block in manifest.split('E: meta-data')[1:]:
        block = block.split('E: ')[0]
        if 'com.google.android.geo.API_KEY' in block:
            match = re.search(r'android:value[^=]*="([^"]+)"', block)
            if match:
                key = match.group(1)
    return {'sha1': fingerprint.group(1).upper(), 'package': package.group(1) if package else None,
            'launcher': launcher.group(1) if launcher else None,
            'debuggable': 'application-debuggable' in badging, 'maps_key': key}


def audit(apk):
    url = json.loads((LOCAL / 'public-opening.json').read_text())['after']['url']
    installed = Path(os.environ['LOCALAPPDATA']) / 'Android/Sdk/build-tools'
    tools = max((p for p in installed.iterdir() if re.fullmatch(r'\d+\.\d+\.\d+', p.name)),
                key=lambda p: tuple(map(int, p.name.split('.'))))
    env = os.environ.copy()
    env['JAVA_HOME'] = str(Path(os.environ['PROGRAMFILES']) / 'Android/Android Studio/jbr')
    current = android_metadata(apk, tools, env)
    development = android_metadata(ROOT / 'mobile/build/cuidado-ai-installed.apk', tools, env)
    if current['package'] != 'com.cuidadoai.app' or current['debuggable']:
        raise ValueError('NOT_THE_RELEASE_APPLICATION')
    if current['launcher'] != 'com.cuidadoai.app.MainActivity':
        raise ValueError('UNEXPECTED_LAUNCHER')
    if not current['maps_key'] or current['maps_key'] != development['maps_key']:
        raise ValueError('MAPS_KEY_DIFFERS_FROM_APPROVED_DEVELOPMENT')
    if current['sha1'] != EXPECTED_SHA1 or development['sha1'] != EXPECTED_SHA1:
        raise ValueError('NEW_SIGNER_REQUIRES_MAPS_RESTRICTION_REVIEW')
    markers = ['postgresql://', 'postgres://', 'RISK_DATABASE_URL', 'RISK_ALPHA_ADMIN_DSN',
               'RISK_READER_DATABASE_URL', 'FEEDBACK_DATABASE_URL', 'GOOGLE_APPLICATION_CREDENTIALS',
               'service_role', 'cuidado_ai_risk_reader', 'cuidado_ai_feedback_writer',
               'risk_serving_snapshot.parquet', 'CelularesSubtraidos_2026.xlsx',
               'configure-supabase-local', 'activate_approved_snapshot', '-----BEGIN PRIVATE KEY-----',
               '-----BEGIN RSA PRIVATE KEY-----']
    forbidden_suffixes = ('.parquet', '.xlsx', '.duckdb', '.keystore', '.jks', '.p12')
    with zipfile.ZipFile(apk) as archive:
        names = archive.namelist()
        for name in names:
            if name.endswith('/'):
                continue
            if name.lower().endswith(forbidden_suffixes) or Path(name).name in ('.env', '.env.local', 'credentials.json'):
                raise ValueError('FORBIDDEN_APK_FILE')
            data = archive.read(name)
            if any(marker.encode(encoding) in data for marker in markers for encoding in ('utf-8', 'utf-16le')):
                raise ValueError('FORBIDDEN_APK_CONTENT')
        bundle = archive.read('assets/index.android.bundle')
        if url.encode() not in bundle:
            raise ValueError('ALPHA_HTTPS_URL_NOT_EMBEDDED')
        if any(marker.encode() in bundle for marker in ('h3_cell', 'h3_resolution', 'snapshot_id', 'model_version', 'data_version')):
            raise ValueError('INTERNAL_METADATA_IN_CLIENT')
    evidence = {k: v for k, v in current.items() if k != 'maps_key'}
    evidence.update({'apk_sha256': hashlib.sha256(apk.read_bytes()).hexdigest(), 'apk_bytes': apk.stat().st_size,
                     'audited_entries': len(names), 'maps_key_matches_development': True,
                     'certificate_matches_approved_maps_pair': True, 'forbidden_content_found': False,
                     'embedded_bundle': True, 'configured_api_url': url})
    record('preview-apk-audit.json', evidence)
    print(json.dumps(evidence))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('apk', type=Path)
    args = parser.parse_args()
    try:
        audit(args.apk)
    except Exception as error:
        message = str(error)
        print(json.dumps({'status': 'APK_AUDIT_FAILED', 'class': type(error).__name__,
                          'code': message if re.fullmatch('[A-Z_]+', message) else 'VALIDATION_ERROR'}))
        raise SystemExit(1)
