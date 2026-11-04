"""Prepare an allowlisted context and real-image audit; submit only explicitly."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import tarfile

from cloud_common import ROOT, LOCAL, PROJECT, REGION, Cloud, gcloud, record

BUILD_ACCOUNT = f'cuidado-ai-alpha-build@{PROJECT}.iam.gserviceaccount.com'


def context_files():
    names = ['Dockerfile', '.dockerignore', 'data-pipeline/requirements-alpha.txt']
    for module in ('location_query', 'alpha_api'):
        names += [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / 'data-pipeline/src' / module).glob('*.py'))]
    names += ['data-pipeline/src/risk_http/' + name for name in ('__init__.py', 'application.py', 'mobile_projection.py')]
    values = {name: (ROOT / name).read_bytes() for name in names}
    for name, raw in values.items():
        if b'postgresql://' in raw or b'RISK_ALPHA_ADMIN_DSN=' in raw:
            raise ValueError('Potential inline credential in build context')
    return values


def prepare(output_directory=None):
    def save(name, value):
        if output_directory is None:
            record(name, value)
            return
        directory = Path(output_directory).resolve()
        if not directory.is_relative_to(LOCAL.resolve()):
            raise ValueError('Build evidence must remain in the ignored Alpha directory')
        directory.mkdir(parents=True, exist_ok=True)
        (directory / name).write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')
    values = context_files()
    hashes = {name: hashlib.sha256(raw).hexdigest() for name, raw in values.items()}
    identity = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode='w:gz') as archive:
        for name, raw in sorted(values.items()):
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = len(raw), 0o644, 0
            archive.addfile(info, io.BytesIO(raw))
    expected = {'requirements.txt': hashes['data-pipeline/requirements-alpha.txt']}
    expected.update({name.removeprefix('data-pipeline/src/'): value for name, value in hashes.items() if name.startswith('data-pipeline/src/')})
    audit = (
        'import pathlib,hashlib,json,os; '
        f'expected={expected!r}; '
        'root=pathlib.Path("/app"); '
        'actual={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob("*") if p.is_file()}; '
        'assert actual==expected,"Unexpected image application content"; '
        'assert os.getuid()==10001,"Runtime must be non-root"; '
        'assert not any(k in os.environ for k in ("RISK_ALPHA_ADMIN_DSN","RISK_DATABASE_URL","RISK_READER_DATABASE_URL","FEEDBACK_DATABASE_URL")),"Credential baked into image"; '
        'from alpha_api.app import create_app; '
        'from location_query.geography import location_to_serving_cell; '
        'assert location_to_serving_cell(-23.559,-46.615); '
        'app=create_app(reader=object(),feedback=object()); '
        'assert {r.path for r in app.routes}=={"/health","/ready","/v1/risk/location","/v1/feedback"}; '
        'print(json.dumps({"image_audit":"PASS","runtime_uid":os.getuid(),"application_files":len(actual),"admin_data_mobile_env_absent":True}))'
    )
    tag = f'{REGION}-docker.pkg.dev/{PROJECT}/alpha/risk-api:source-{identity[:16]}'
    encoded = base64.b64encode(stream.getvalue()).decode()
    chunks = [encoded[offset:offset + 8000] for offset in range(0, len(encoded), 8000)]
    config = {
        'serviceAccount': f'projects/{PROJECT}/serviceAccounts/{BUILD_ACCOUNT}',
        'timeout': '600s', 'options': {'logging': 'CLOUD_LOGGING_ONLY', 'machineType': 'E2_STANDARD_2'},
        'steps': [
            {'name': 'gcr.io/cloud-builders/docker', 'entrypoint': 'bash', 'args': [
                '-c', 'printf %s "$$@" | base64 -d | tar -xz', 'context', *chunks]},
            {'name': 'gcr.io/cloud-builders/docker', 'args': ['build', '--pull', '-t', tag, '.']},
            {'name': 'gcr.io/cloud-builders/docker', 'args': ['run', '--rm', '--entrypoint', 'python', tag, '-B', '-c', audit]},
        ],
        'images': [tag],
    }
    save('cloud-build.json', config)
    evidence = {'source_sha256': identity, 'source_files': hashes, 'source_bytes': sum(map(len, values.values())),
                'image_tag': tag, 'build_region': REGION, 'source_bucket': None, 'timeout_seconds': 600}
    save('build-context-audit.json', evidence)
    return evidence


def provision_build_identity():
    gcloud(['services', 'enable', 'cloudbuild.googleapis.com', '--project=' + PROJECT])
    cloud = Cloud()
    endpoint = f'https://iam.googleapis.com/v1/projects/{PROJECT}/serviceAccounts'
    if cloud.request('GET', endpoint + '/' + BUILD_ACCOUNT, missing_ok=True) is None:
        cloud.request('POST', endpoint, {'accountId': 'cuidado-ai-alpha-build',
            'serviceAccount': {'displayName': 'Temporary Alpha container build'}})
    gcloud(['artifacts', 'repositories', 'add-iam-policy-binding', 'alpha', '--location=' + REGION,
            '--project=' + PROJECT, '--member=serviceAccount:' + BUILD_ACCOUNT, '--role=roles/artifactregistry.writer'])
    gcloud(['projects', 'add-iam-policy-binding', PROJECT, '--member=serviceAccount:' + BUILD_ACCOUNT,
            '--role=roles/logging.logWriter', '--condition=None'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--submit', action='store_true', help='Requires explicit approval for the temporary build account and Cloud Build.')
    args = parser.parse_args()
    try:
        evidence = prepare()
        if args.submit:
            previous_attempt = json.loads((LOCAL / 'build-attempt.json').read_text()) if (LOCAL / 'build-attempt.json').exists() else {}
            if (previous_attempt and not previous_attempt.get('rejected_before_creation')) or (LOCAL / 'build-submission.json').exists():
                raise ValueError('A build was already attempted; inspect it, never automatically resubmit.')
            provision_build_identity()
            previous = gcloud(['builds', 'list', '--region=' + REGION, '--project=' + PROJECT, '--limit=1'])
            if previous:
                raise ValueError('Existing build found; one-build authorization requires review.')
            record('build-attempt.json', {'single_build_authorized': True, 'source_sha256': evidence['source_sha256']})
            result = gcloud(['builds', 'submit', '--no-source', '--config=' + str(LOCAL / 'cloud-build.json'),
                             '--region=' + REGION, '--project=' + PROJECT, '--async'])
            evidence['build_id'] = result['id']
            record('build-submission.json', evidence)
        print(json.dumps(evidence))
    except Exception as error:
        from cloud_common import CloudError
        print(json.dumps({'status': 'BUILD_PREPARATION_FAILED', 'class': type(error).__name__,
                          'code': str(error) if isinstance(error, CloudError) else 'LOCAL_ERROR'}))
        raise SystemExit(1)
