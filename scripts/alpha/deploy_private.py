"""Deploy a verified image privately and test only the inactive snapshot lifecycle."""
from datetime import datetime, timezone
import json
import urllib.error
import urllib.request

from cloud_common import Cloud, gcloud, record, PROJECT, REGION, LOCAL
from render_cloud_run import manifest


def request(url, path, token=None, body=None):
    headers = {} if token is None else {'Authorization': 'Bearer ' + token}
    data = None if body is None else json.dumps(body).encode()
    if data is not None:
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(url + path, headers=headers, data=data)
    try:
        response = urllib.request.urlopen(req, timeout=45)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        raw = response.read()
        try:
            result = json.loads(raw)
        except ValueError:
            result = None  # Do not print provider HTML or account details.
        return {'http_status': response.status, 'body': result,
                'request_id': response.headers.get('X-Request-ID')}


def main():
    submission = json.loads((LOCAL / 'build-submission.json').read_text())
    build = gcloud(['builds', 'describe', submission['build_id'], '--project=' + PROJECT, '--region=' + REGION])
    if build['status'] != 'SUCCESS' or len(build.get('steps', [])) != 3 or any(s.get('status') != 'SUCCESS' for s in build['steps']):
        raise ValueError('VERIFIED_BUILD_REQUIRED')
    image = build['results']['images'][0]
    if image['name'] != submission['image_tag']:
        raise ValueError('BUILD_IMAGE_MISMATCH')
    immutable = image['name'].split(':')[0] + '@' + image['digest']
    versions = json.loads((LOCAL / 'runtime-credentials-validation.json').read_text())['secret_versions']
    desired = manifest(immutable, versions['cuidado-ai-alpha-reader-dsn'],
                       versions['cuidado-ai-alpha-feedback-dsn'], versions['cuidado-ai-alpha-supabase-ca'])
    record('cloud-run-service.json', desired)
    cloud = Cloud()
    # Do not rely on the default if someone has already granted public invocation.
    project_policy = cloud.request('POST', f'https://cloudresourcemanager.googleapis.com/v1/projects/{PROJECT}:getIamPolicy', {})
    if any(m in ('allUsers', 'allAuthenticatedUsers') for b in project_policy.get('bindings', []) for m in b['members']):
        raise ValueError('PUBLIC_PROJECT_BINDING_REQUIRES_REVIEW')
    service_policy = cloud.request('GET', f'https://run.googleapis.com/v2/projects/{PROJECT}/locations/{REGION}/services/cuidado-ai-alpha:getIamPolicy', missing_ok=True)
    if service_policy and any(m in ('allUsers', 'allAuthenticatedUsers') for b in service_policy.get('bindings', []) for m in b['members']):
        raise ValueError('EXISTING_PUBLIC_SERVICE_BINDING')
    gcloud(['run', 'services', 'replace', str(LOCAL / 'cloud-run-service.json'), '--project=' + PROJECT, '--region=' + REGION])
    actual = gcloud(['run', 'services', 'describe', 'cuidado-ai-alpha', '--project=' + PROJECT, '--region=' + REGION])
    policy = gcloud(['run', 'services', 'get-iam-policy', 'cuidado-ai-alpha', '--project=' + PROJECT, '--region=' + REGION])
    if any(m in ('allUsers', 'allAuthenticatedUsers') for b in policy.get('bindings', []) for m in b['members']):
        raise ValueError('PUBLIC_SERVICE_BINDING')
    spec = actual['spec']['template']['spec']
    wanted = desired['spec']['template']['spec']
    for key in ('serviceAccountName', 'containerConcurrency', 'timeoutSeconds'):
        if spec[key] != wanted[key]:
            raise ValueError('RUNTIME_GUARDRAIL_MISMATCH')
    limits = spec['containers'][0]['resources']['limits']
    if limits.get('cpu') not in ('1', '1000m') or limits.get('memory') != '512Mi':
        raise ValueError('RESOURCE_GUARDRAIL_MISMATCH')
    annotations = actual['spec']['template']['metadata']['annotations']
    if annotations.get('autoscaling.knative.dev/maxScale') != '1' or annotations.get('autoscaling.knative.dev/minScale', '0') != '0':
        raise ValueError('SCALING_GUARDRAIL_MISMATCH')
    if actual['metadata']['annotations'].get('run.googleapis.com/invoker-iam-disabled', 'false') != 'false':
        raise ValueError('IAM_REQUIRED')
    url = actual['status']['url']
    if not url.startswith('https://') or not url.endswith('.run.app'):
        raise ValueError('UNEXPECTED_SERVICE_URL')
    smoke_start = datetime.now(timezone.utc).isoformat()
    anonymous = request(url, '/health')
    if anonymous['http_status'] not in (401, 403):
        raise ValueError('UNAUTHENTICATED_REQUEST_NOT_REJECTED')
    token = gcloud(['auth', 'print-identity-token'], plain=True)
    health = request(url, '/health', token)
    ready = request(url, '/ready', token)
    risk = request(url, '/v1/risk/location', token, {'latitude': -23.559, 'longitude': -46.615})
    if health['http_status'] != 200 or ready['http_status'] != 503:
        raise ValueError('HEALTH_LIFECYCLE_MISMATCH')
    if risk['http_status'] != 503 or risk['body'].get('status') != 'NO_ACTIVE_SNAPSHOT':
        raise ValueError('INACTIVE_SNAPSHOT_LIFECYCLE_MISMATCH')
    evidence = {'url': url, 'digest': immutable, 'revision': actual['status']['latestReadyRevisionName'],
                'build_id': submission['build_id'], 'secret_versions': versions,
                'scale': {'min': 0, 'max': 1, 'cpu': 1, 'memory': '512Mi', 'concurrency': 8, 'timeout_seconds': 20},
                'iam_private': True, 'anonymous_status': anonymous['http_status'],
                'smoke_start': smoke_start, 'health': health, 'ready': ready, 'risk': risk,
                'snapshot_activated': False}
    record('private-deploy-evidence.json', evidence)
    print(json.dumps(evidence))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        from cloud_common import CloudError
        print(json.dumps({'status': 'PRIVATE_DEPLOY_VALIDATION_FAILED', 'class': type(error).__name__,
                          'code': str(error) if isinstance(error, (CloudError, ValueError)) else 'LOCAL_ERROR'}))
        raise SystemExit(1)
