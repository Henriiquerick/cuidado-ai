"""Audit the single consolidated APK; output only public metadata/booleans."""
import hashlib
import json
import os
import re
from pathlib import Path
import subprocess
import zipfile
from cloud_common import ROOT,LOCAL
from audit_preview_apk import audit as base_audit,android_metadata
from probe_remote_auth import public_config
from publish_feedback_compatibility import admin

RELEASE=LOCAL/'sprint294'


def verify_sdk_key_prefix(bundle):
    """Distinguish the SDK's bare type prefix from a secret in Hermes strings."""
    path=RELEASE/'audit-bundle.hbc'
    path.write_bytes(bundle)
    try:
        result=subprocess.run([str(ROOT/'mobile/node_modules/hermes-compiler/hermesc/win64-bin/hermesc.exe'),
            '-b','-dump-bytecode',str(path)],capture_output=True,timeout=120)
    finally:
        path.unlink(missing_ok=True)
    if result.returncode:raise ValueError('HERMES_STRING_AUDIT_FAILED')
    strings=[match.group(1) for line in result.stdout.decode('utf-8',errors='replace').splitlines()
        if (match:=re.match(r'^[si]\d+\[[^\]]+\]: (.*)$',line))]
    matches=[value for value in strings if 'sb_secret_' in value]
    if matches!=['sb_secret_'] or bundle.count(b'sb_secret_')!=1:
        raise ValueError('PRIVILEGED_SUPABASE_KEY_MARKER')


def audit():
    apk=RELEASE/'cuidado-ai-sprint294-preview.apk'
    r8=json.loads((RELEASE/'build-r8-evidence.json').read_text())
    if not (r8.get('finished') and r8.get('r8_task_seen') and r8.get('gradle_success')):
        raise ValueError('SUCCESSFUL_R8_BUILD_EVIDENCE_REQUIRED')
    expected=json.loads((RELEASE/'build-attempt.json').read_text())['source_sha256']
    if any(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()!=h for p,h in expected.items()):
        raise ValueError('SOURCE_CHANGED_SINCE_SUBMISSION')
    previous=LOCAL/'preview-apk-audit.json'
    saved=previous.read_bytes() if previous.exists() else None
    try:
        base_audit(apk)
        evidence=json.loads(previous.read_text())
    finally:
        if saved is not None:previous.write_bytes(saved)
    url,key=public_config()
    with admin() as conn,conn.transaction():
        conn.execute('SET TRANSACTION READ ONLY')
        addresses=[row[0] for row in conn.execute('SELECT email_normalized FROM alpha_private.enrollments')]
    with zipfile.ZipFile(apk) as archive:
        bundle=archive.read('assets/index.android.bundle')
        if url.encode() not in bundle or key.encode() not in bundle:
            raise ValueError('APPROVED_PUBLIC_AUTH_CONFIG_NOT_EMBEDDED')
        verify_sdk_key_prefix(bundle)
        for name in archive.namelist():
            if name.endswith('/'):continue
            if Path(name).name.startswith('.env'):
                raise ValueError('ENV_FILE_IN_APK')
            data=archive.read(name)
            if name!='assets/index.android.bundle' and (b'sb_secret_' in data or 'sb_secret_'.encode('utf-16le') in data):
                raise ValueError('PRIVILEGED_SUPABASE_KEY_MARKER')
            if any(address.encode(encoding) in data for address in addresses for encoding in ('utf-8','utf-16le')):
                raise ValueError('ENROLLMENT_ADDRESS_IN_APK')
            if re.search(rb'eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}',data):
                raise ValueError('JWT_LITERAL_IN_APK')
    addresses=None
    evidence.update(build_id=json.loads((RELEASE/'build.json').read_text())['id'],
        sdk_version='58.0.0',app_version='1.0.0',app_build_version='1',
        public_auth_config_matches=True,source_matches_submission=True,r8_verified=True,
        sdk_secret_prefix_only=True,
        enrollment_address_not_embedded=True,jwt_literal_not_found=True)
    (RELEASE/'apk-audit.json').write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in evidence.items() if k!='configured_api_url'}))


def install():
    apk=RELEASE/'cuidado-ai-sprint294-preview.apk'
    audit=json.loads((RELEASE/'apk-audit.json').read_text())
    if audit.get('r8_verified') is not True:raise ValueError('R8_AUDIT_REQUIRED')
    if hashlib.sha256(apk.read_bytes()).hexdigest()!=audit['apk_sha256']:raise ValueError('APK_HASH_CHANGED')
    adb=Path(os.environ['LOCALAPPDATA'])/'Android/Sdk/platform-tools/adb.exe'
    def call(*args):
        result=subprocess.run([str(adb),*args],capture_output=True,timeout=180)
        if result.returncode:raise ValueError('ADB_COMMAND_FAILED')
        return result.stdout.decode('utf-8',errors='replace')
    if sum(line.endswith('\tdevice') for line in call('devices').splitlines())!=1:raise ValueError('ONE_AUTHORIZED_DEVICE_REQUIRED')
    if 'Success' not in call('-d','install','-r',str(apk)):raise ValueError('INSTALL_FAILED_DATA_NOT_CLEARED')
    installed=[line.removeprefix('package:') for line in call('-d','shell','pm','path','com.cuidadoai.app').splitlines() if line.endswith('/base.apk')]
    if len(installed)!=1 or call('-d','shell','sha256sum',installed[0]).split()[0]!=audit['apk_sha256']:
        raise ValueError('INSTALLED_HASH_MISMATCH')
    if 'Status: ok' not in call('-d','shell','am','start','-W','-n','com.cuidadoai.app/.MainActivity'):
        raise ValueError('LAUNCH_NOT_CONFIRMED')
    result={'installed':True,'installed_hash_matches':True,'data_cleared':False,'permissions_auto_granted':False,'physical_validation':'PENDING'}
    (RELEASE/'installation.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation',choices=('audit','install'))
    args=parser.parse_args()
    try: {'audit':audit,'install':install}[args.operation]()
    except Exception as error:
        print(json.dumps({'status':'STOP','exception_class':type(error).__name__,
            'code':str(error) if isinstance(error,ValueError) and str(error).replace('_','').isupper() else 'AUDIT_OR_INSTALL_FAILED'}))
        raise SystemExit(1)
