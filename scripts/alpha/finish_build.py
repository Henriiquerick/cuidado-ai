"""Inspect the single build and remove its temporary identity when terminal."""
import json
import time
from cloud_common import Cloud, gcloud, record, LOCAL, PROJECT, REGION
from build_runtime import BUILD_ACCOUNT


def main():
    submission = json.loads((LOCAL / 'build-submission.json').read_text())
    result = gcloud(['builds', 'describe', submission['build_id'], '--region=' + REGION, '--project=' + PROJECT])
    evidence = {key: result.get(key) for key in ('id', 'status', 'createTime', 'startTime', 'finishTime', 'timeout')}
    evidence['steps'] = [{'status': s.get('status'), 'timing': s.get('timing')} for s in result.get('steps', [])]
    evidence['images'] = result.get('results', {}).get('images', [])
    evidence['machine_type'] = result.get('options', {}).get('machineType')
    if result['status'] in ('QUEUED', 'WORKING', 'PENDING'):
        print(json.dumps(evidence))
        return
    cloud = Cloud()
    account = f'https://iam.googleapis.com/v1/projects/{PROJECT}/serviceAccounts/{BUILD_ACCOUNT}'
    if cloud.request('GET', account, missing_ok=True) is not None:
        gcloud(['artifacts', 'repositories', 'remove-iam-policy-binding', 'alpha', '--location=' + REGION,
                '--project=' + PROJECT, '--member=serviceAccount:' + BUILD_ACCOUNT, '--role=roles/artifactregistry.writer'])
        gcloud(['projects', 'remove-iam-policy-binding', PROJECT, '--member=serviceAccount:' + BUILD_ACCOUNT,
                '--role=roles/logging.logWriter', '--condition=None'])
        cloud.request('DELETE', account)
    for attempt in range(6):
        if cloud.request('GET', account, missing_ok=True) is None:
            break
        if attempt == 5:
            raise ValueError('BUILD_ACCOUNT_NOT_REMOVED')
        time.sleep(2)  # IAM deletion can take a few seconds to propagate.
    evidence['temporary_build_account_removed'] = True
    record('build-result.json', evidence)
    print(json.dumps(evidence))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        from cloud_common import CloudError
        print(json.dumps({'status': 'BUILD_FINALIZATION_FAILED', 'class': type(error).__name__,
                          'code': str(error) if isinstance(error, CloudError) else 'LOCAL_ERROR'}))
        raise SystemExit(1)
