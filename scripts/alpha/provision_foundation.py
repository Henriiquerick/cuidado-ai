"""Provision only the explicitly approved private Alpha foundation; no deployment."""
import json
from cloud_common import Cloud, gcloud, record, secret_url, PROJECT, REGION, RUNTIME

SECRETS = ('cuidado-ai-alpha-reader-dsn', 'cuidado-ai-alpha-feedback-dsn', 'cuidado-ai-alpha-supabase-ca')
APIS = ('run.googleapis.com', 'artifactregistry.googleapis.com', 'secretmanager.googleapis.com', 'iam.googleapis.com')


def main():
    enabled = gcloud(['services', 'list', '--enabled', '--project=' + PROJECT])
    before = {item['config']['name'] for item in enabled}
    missing = sorted(set(APIS) - before)
    if missing:
        gcloud(['services', 'enable', *missing, '--project=' + PROJECT])
    cloud = Cloud()
    account = f'https://iam.googleapis.com/v1/projects/{PROJECT}/serviceAccounts/{RUNTIME}'
    if cloud.request('GET', account, missing_ok=True) is None:
        cloud.request('POST', f'https://iam.googleapis.com/v1/projects/{PROJECT}/serviceAccounts', {
            'accountId': 'cuidado-ai-alpha-runtime', 'serviceAccount': {'displayName': 'Cuidado Ai Alpha runtime'},
        })
    repo = f'https://artifactregistry.googleapis.com/v1/projects/{PROJECT}/locations/{REGION}/repositories/alpha'
    if cloud.request('GET', repo, missing_ok=True) is None:
        gcloud(['artifacts', 'repositories', 'create', 'alpha', '--repository-format=docker',
                '--location=' + REGION, '--project=' + PROJECT, '--description=Cuidado Ai Alpha runtime only'])
    for name in SECRETS:
        if cloud.request('GET', secret_url(name), missing_ok=True) is None:
            cloud.request('POST', f'https://secretmanager.googleapis.com/v1/projects/{PROJECT}/secrets?secretId={name}', {
                'replication': {'userManaged': {'replicas': [{'location': REGION}]}},
                'labels': {'app': 'cuidado-ai', 'stage': 'alpha'},
            })
        policy = cloud.request('GET', secret_url(name) + ':getIamPolicy')
        bindings = policy.setdefault('bindings', [])
        member = 'serviceAccount:' + RUNTIME
        binding = next((b for b in bindings if b['role'] == 'roles/secretmanager.secretAccessor' and not b.get('condition')), None)
        if binding is None:
            binding = {'role': 'roles/secretmanager.secretAccessor', 'members': []}
            bindings.append(binding)
        if member not in binding['members']:
            binding['members'].append(member)
            cloud.request('POST', secret_url(name) + ':setIamPolicy', {'policy': policy})
    # Exclude only this service's automatic request logs. Preserve all other sinks.
    base = f'https://logging.googleapis.com/v2/projects/{PROJECT}/sinks'
    sinks = cloud.request('GET', base).get('sinks', [])
    exclusion = {
        'name': 'cuidado-ai-alpha-request-metadata',
        'description': 'Alpha privacy: do not retain automatic request IP and URL metadata.',
        'filter': 'resource.type="cloud_run_revision" AND resource.labels.service_name="cuidado-ai-alpha" AND log_id("run.googleapis.com/requests")',
        'disabled': False,
    }
    updated = []
    for sink in sinks:
        if sink['name'] == '_Required':
            continue  # Required audit-only sink cannot retain run request logs.
        exclusions = [x for x in sink.get('exclusions', []) if x['name'] != exclusion['name']]
        exclusions.append(exclusion)
        cloud.request('PATCH', base + '/' + sink['name'] + '?updateMask=exclusions', {'exclusions': exclusions})
        updated.append(sink['name'])
    value = {'enabled_apis': missing, 'service_account': RUNTIME, 'repository': repo,
             'secrets': list(SECRETS), 'secret_replica_region': REGION,
             'request_log_exclusion_sinks': updated, 'deployed': False}
    record('foundation.json', value)
    print(json.dumps(value))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        from cloud_common import CloudError
        print(json.dumps({'status': 'FOUNDATION_FAILED', 'class': type(error).__name__,
                          'code': str(error) if isinstance(error, CloudError) else 'LOCAL_ERROR'}))
        raise SystemExit(1)
