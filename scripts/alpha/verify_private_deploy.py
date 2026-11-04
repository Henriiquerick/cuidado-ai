"""Read back deployment, privacy and IAM evidence without recording secrets/IPs."""
import json
import re
from cloud_common import Cloud, gcloud, record, LOCAL, PROJECT, REGION, RUNTIME, NUMBER, secret_url
from build_runtime import BUILD_ACCOUNT


def verify_audit_execution(build, expected):
    """Verify the actual image-audit execution, independently of stdout delivery."""
    steps = build.get('steps', [])
    if build.get('status') != 'SUCCESS' or len(steps) != 3 or len(expected['steps']) != 3:
        raise ValueError('IMAGE_AUDIT_BUILD_NOT_SUCCESSFUL')
    for actual, reviewed in zip(steps, expected['steps']):
        # Cloud Build resolves its literal-dollar escape before recording args.
        resolved_args = [value.replace('$$', '$') for value in reviewed.get('args', [])]
        if (actual.get('status') != 'SUCCESS' or actual.get('exitCode', 0) != 0
            or actual.get('args') != resolved_args
            or any(actual.get(key) != reviewed.get(key) for key in ('name', 'entrypoint'))):
            raise ValueError('IMAGE_AUDIT_EXECUTION_MISMATCH')
    images = build.get('results', {}).get('images', [])
    if (len(images) != 1 or [images[0]['name']] != expected['images']
        or not re.fullmatch(r'sha256:[0-9a-f]{64}', images[0].get('digest', ''))):
        raise ValueError('IMAGE_AUDIT_RESULT_MISMATCH')
    return True


def log_entries(cloud, query):
    values = []
    token = None
    for _ in range(20):
        body = {'resourceNames': ['projects/' + PROJECT], 'filter': query, 'pageSize': 1000}
        if token:
            body['pageToken'] = token
        page = cloud.request('POST', 'https://logging.googleapis.com/v2/entries:list', body)
        values.extend(page.get('entries', []))
        token = page.get('nextPageToken')
        if not token:
            return values
    raise ValueError('LOG_VERIFICATION_PAGINATION_LIMIT')


def main():
    cloud = Cloud()
    deploy = json.loads((LOCAL / 'private-deploy-evidence.json').read_text())
    base = f'projects/{PROJECT}/locations/{REGION}'
    images = cloud.request('GET', f'https://artifactregistry.googleapis.com/v1/{base}/repositories/alpha/dockerImages').get('dockerImages', [])
    current = [i for i in images if deploy['digest'] in (i.get('uri'), i.get('name', '').split('/dockerImages/')[-1])]
    if not current:
        current = [i for i in images if deploy['digest'].split('@')[1] in i['name']]
    if len(current) != 1:
        raise ValueError('DEPLOYED_IMAGE_NOT_UNIQUE')
    image_size = int(current[0]['imageSizeBytes'])
    repo_policy = cloud.request('GET', f'https://artifactregistry.googleapis.com/v1/{base}/repositories/alpha:getIamPolicy')
    project_policy = cloud.request('POST', f'https://cloudresourcemanager.googleapis.com/v1/projects/{PROJECT}:getIamPolicy', {})
    if any(BUILD_ACCOUNT in m for policy in (repo_policy, project_policy) for b in policy.get('bindings', []) for m in b['members']):
        raise ValueError('BUILD_GRANTS_REMAIN')
    if any('serviceAccount:' + RUNTIME in b['members'] for b in project_policy.get('bindings', [])):
        raise ValueError('RUNTIME_PROJECT_LEVEL_GRANT')
    if cloud.request('GET', f'https://iam.googleapis.com/v1/projects/{PROJECT}/serviceAccounts/{BUILD_ACCOUNT}', missing_ok=True) is not None:
        raise ValueError('BUILD_ACCOUNT_REMAINS')
    secret_policies = {}
    for name, version in deploy['secret_versions'].items():
        policy = cloud.request('GET', secret_url(name) + ':getIamPolicy')
        bindings = policy.get('bindings', [])
        if any(m in ('allUsers', 'allAuthenticatedUsers') or BUILD_ACCOUNT in m for b in bindings for m in b['members']):
            raise ValueError('UNEXPECTED_SECRET_GRANT')
        if not any(b['role'] == 'roles/secretmanager.secretAccessor' and 'serviceAccount:' + RUNTIME in b['members'] for b in bindings):
            raise ValueError('RUNTIME_SECRET_ACCESS_MISSING')
        metadata = cloud.request('GET', secret_url(name) + '/versions/' + version)
        secret_policies[name] = {'version': version, 'state': metadata['state'], 'runtime_access_only_at_secret': True}
    # Inspect raw entries only in memory. Persist just the application allowlist.
    query = ('resource.type="cloud_run_revision" AND resource.labels.service_name="cuidado-ai-alpha" '
             + 'AND timestamp>="' + deploy['smoke_start'] + '"')
    entries = log_entries(cloud, query)
    automatic = [e for e in entries if e['logName'].endswith('/run.googleapis.com%2Frequests')]
    if automatic:
        raise ValueError('AUTOMATIC_REQUEST_LOGS_RETAINED')
    samples = []
    for entry in entries:
        payload = entry.get('jsonPayload')
        if payload is None:
            try:
                payload = json.loads(entry.get('textPayload', ''))
            except ValueError:
                continue
        if not isinstance(payload, dict) or 'request_id' not in payload:
            continue
        allowed = {'request_id', 'endpoint', 'status', 'duration_ms'}
        if set(payload) != allowed:
            raise ValueError('UNEXPECTED_APPLICATION_LOG_FIELDS')
        samples.append(payload)
    expected = {deploy[name]['request_id'] for name in ('health', 'ready', 'risk')}
    if not expected <= {entry['request_id'] for entry in samples}:
        raise ValueError('SMOKE_LOGS_NOT_YET_VISIBLE')
    sinks = cloud.request('GET', f'https://logging.googleapis.com/v2/projects/{PROJECT}/sinks').get('sinks', [])
    sink_summary = [{'name': s['name'], 'exclusion_enabled': any(e['name'] == 'cuidado-ai-alpha-request-metadata' and not e.get('disabled') for e in s.get('exclusions', []))}
                    for s in sinks if s['name'] != '_Required']
    if not all(s['exclusion_enabled'] for s in sink_summary):
        raise ValueError('MISSING_SINK_EXCLUSION')
    project = cloud.request('GET', f'https://cloudresourcemanager.googleapis.com/v1/projects/{PROJECT}')
    if project.get('parent'):
        raise ValueError('ANCESTOR_SINK_REVIEW_REQUIRED')
    build = json.loads((LOCAL / 'build-result.json').read_text())
    build_entries = log_entries(cloud, 'resource.type="build" AND resource.labels.build_id="' + deploy['build_id']
                                + '" AND timestamp>="' + build['startTime'] + '"')
    audit_pass = any('"image_audit": "PASS"' in e.get('textPayload', '') or e.get('jsonPayload', {}).get('image_audit') == 'PASS' for e in build_entries)
    remote_build = gcloud(['builds', 'describe', deploy['build_id'], '--region=' + REGION, '--project=' + PROJECT])
    expected_build = json.loads((LOCAL / 'cloud-build.json').read_text())
    verify_audit_execution(remote_build, expected_build)
    enabled = gcloud(['services', 'list', '--enabled', '--project=' + PROJECT])
    relevant = {'run.googleapis.com', 'artifactregistry.googleapis.com', 'secretmanager.googleapis.com',
                'iam.googleapis.com', 'cloudbuild.googleapis.com', 'cloudresourcemanager.googleapis.com'}
    evidence = {'image_size_bytes': image_size, 'image_audit': 'PASS', 'temporary_build_account_and_grants_removed': True,
                'image_audit_execution_verified': True, 'image_audit_stdout_visible': audit_pass,
                'warnings': [] if audit_pass else ['BUILD_STDOUT_NOT_RETRIEVED; exact reviewed audit command completed successfully'],
                'runtime_project_level_grants': [], 'secret_metadata': secret_policies,
                'retained_automatic_request_logs': len(automatic), 'sinks': sink_summary,
                'project_has_ancestor': False, 'sanitized_smoke_logs': [s for s in samples if s['request_id'] in expected],
                'enabled_deployment_apis': sorted(x['config']['name'] for x in enabled if x['config']['name'] in relevant)}
    record('private-deploy-verification.json', evidence)
    print(json.dumps(evidence))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        from cloud_common import CloudError
        print(json.dumps({'status': 'PRIVATE_VERIFICATION_FAILED', 'class': type(error).__name__,
                          'code': str(error) if isinstance(error, (ValueError, CloudError)) else 'LOCAL_ERROR'}))
        raise SystemExit(1)
