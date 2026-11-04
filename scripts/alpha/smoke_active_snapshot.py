"""Read-only IAM smoke and baseline comparison; no deployment or location logs."""
import argparse
from datetime import date, datetime, timezone
import hashlib
import json
import os
import time

import psycopg

from cloud_common import Cloud, gcloud, record, LOCAL, PROJECT, REGION
from prepare_supabase import approved_bundle
from deploy_private import request
from verify_private_deploy import log_entries
from provision_runtime_credentials import existing_secret, CA
from location_query.geography import location_to_serving_cell
from location_query.service import assess_location
from risk_http.mobile_projection import project_mobile
from alpha_api.database import RemoteReader

POINT = (-23.559, -46.615)  # Approved synthetic test; never emitted into logs.


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def baseline():
    bundle = approved_bundle(LOCAL / 'approved-serving')
    cell = location_to_serving_cell(*POINT)
    row = next(r for r in bundle.rows if r['h3_cell'] == cell)
    stored = row | {'snapshot_id': bundle.snapshot_id, 'serving_contract_version': row['contract_version'],
                    'reference_start': date.fromisoformat(row['reference_start']),
                    'reference_end': date.fromisoformat(row['reference_end'])}
    class Reader:
        def lookup(self, requested):
            if requested != cell:
                raise ValueError('BASELINE_CELL_MISMATCH')
            return stored
    internal = assess_location(*POINT, Reader())
    for scope, target in {'overall': 85.4962, 'theft': 76.2448, 'robbery': 52.1760}.items():
        if abs(internal[scope]['index'] - target) > 0.0001 or internal[scope]['confidence'] != 'MEDIUM':
            raise ValueError('APPROVED_BASELINE_MISMATCH')
    return internal


def safety(cloud):
    service = gcloud(['run', 'services', 'describe', 'cuidado-ai-alpha', '--project=' + PROJECT, '--region=' + REGION])
    policy = gcloud(['run', 'services', 'get-iam-policy', 'cuidado-ai-alpha', '--project=' + PROJECT, '--region=' + REGION])
    project_policy = cloud.request('POST', f'https://cloudresourcemanager.googleapis.com/v1/projects/{PROJECT}:getIamPolicy', {})
    for p in (policy, project_policy):
        if any(m in ('allUsers', 'allAuthenticatedUsers') for b in p.get('bindings', []) for m in b['members']):
            raise ValueError('PUBLIC_IAM_BINDING')
    annotations = service['metadata']['annotations']
    revision_annotations = service['spec']['template']['metadata']['annotations']
    spec = service['spec']['template']['spec']
    limits = spec['containers'][0]['resources']['limits']
    if (annotations.get('run.googleapis.com/invoker-iam-disabled', 'false') != 'false'
        or annotations.get('run.googleapis.com/maxScale') != '1'
        or annotations.get('run.googleapis.com/minScale', '0') != '0'
        or revision_annotations.get('autoscaling.knative.dev/maxScale') != '1'
        or revision_annotations.get('autoscaling.knative.dev/minScale', '0') != '0'
        or spec['containerConcurrency'] != 8 or spec['timeoutSeconds'] != 20
        or limits.get('cpu') not in ('1', '1000m') or limits.get('memory') != '512Mi'):
        raise ValueError('CLOUD_GUARDRAIL_DIVERGENCE')
    previous = json.loads((LOCAL / 'private-deploy-evidence.json').read_text())
    if (spec['containers'][0]['image'] != previous['digest']
        or service['status']['latestReadyRevisionName'] != previous['revision']):
        raise ValueError('CLOUD_REVISION_DIVERGENCE')
    sinks = cloud.request('GET', f'https://logging.googleapis.com/v2/projects/{PROJECT}/sinks').get('sinks', [])
    for sink in sinks:
        if sink['name'] != '_Required' and not any(e['name'] == 'cuidado-ai-alpha-request-metadata' and not e.get('disabled') for e in sink.get('exclusions', [])):
            raise ValueError('LOG_EXCLUSION_MISSING')
    return {'url': service['status']['url'], 'revision': service['status']['latestReadyRevisionName'],
            'spec_sha256': digest(service['spec']), 'annotations_sha256': digest(annotations),
            'iam_sha256': digest([policy, project_policy]), 'logging_policy_sha256': digest(sinks), 'private_iam': True}


def smoke():
    expected = baseline()
    cloud = Cloud()
    before = json.loads((LOCAL / 'activation-cloud-preflight.json').read_text())['safety']
    if safety(cloud) != before:
        raise ValueError('CLOUD_CONFIGURATION_CHANGED')
    token = gcloud(['auth', 'print-identity-token'], plain=True)
    started = datetime.now(timezone.utc).isoformat()
    responses = {}
    for name, path, body in (('health', '/health', None), ('ready', '/ready', None),
                             ('risk', '/v1/risk/location', {'latitude': POINT[0], 'longitude': POINT[1]})):
        start = time.perf_counter()
        responses[name] = request(before['url'], path, token, body)
        responses[name]['roundtrip_ms'] = round((time.perf_counter() - start) * 1000, 2)
    anonymous = request(before['url'], '/health')
    if anonymous['http_status'] not in (401, 403):
        raise ValueError('ANONYMOUS_ACCESS_NOT_DENIED')
    if responses['health']['http_status'] != 200 or responses['health']['body'] != {'status': 'ALIVE'}:
        raise ValueError('HEALTH_MISMATCH')
    if responses['ready']['http_status'] != 200 or responses['ready']['body'] != {'status': 'READY'}:
        raise ValueError('READY_MISMATCH')
    if responses['risk']['http_status'] != 200 or responses['risk']['body'] != project_mobile(expected):
        raise ValueError('REMOTE_CONTRACT_BASELINE_MISMATCH')
    # Compare the internal reasons separately: the mobile projection omits them.
    _, raw = existing_secret(cloud, 'cuidado-ai-alpha-reader-dsn')
    options = psycopg.conninfo.conninfo_to_dict(raw.decode())
    options['sslrootcert'] = str(CA.resolve())
    previous = os.environ.get('RISK_READER_DATABASE_URL')
    try:
        os.environ['RISK_READER_DATABASE_URL'] = psycopg.conninfo.make_conninfo(**options)
        internal = assess_location(*POINT, RemoteReader())
    finally:
        if previous is None:
            os.environ.pop('RISK_READER_DATABASE_URL', None)
        else:
            os.environ['RISK_READER_DATABASE_URL'] = previous
        raw = options = None
    if internal != expected:
        raise ValueError('INTERNAL_REASONS_OR_METADATA_MISMATCH')
    after = safety(cloud)
    if after != before:
        raise ValueError('CLOUD_CONFIGURATION_CHANGED')
    evidence = {'started_at': started, 'url': before['url'], 'snapshot_id': expected['snapshot_id'],
                'responses': responses, 'anonymous_http_status': anonymous['http_status'],
                'baseline_source': 'approved local serving bundle; existing query service and canonical H3',
                'baseline_exact_match': True, 'internal_reasons_exact_match': True,
                'baseline_scopes': {s: expected[s] for s in ('overall', 'theft', 'robbery')},
                'cloud_state_before': before, 'cloud_state_after': after, 'configuration_unchanged': True}
    record('active-snapshot-smoke.json', evidence)
    print(json.dumps(evidence))


def logs():
    evidence = json.loads((LOCAL / 'active-snapshot-smoke.json').read_text())
    cloud = Cloud()
    entries = log_entries(cloud, 'resource.type="cloud_run_revision" AND resource.labels.service_name="cuidado-ai-alpha" AND timestamp>="' + evidence['started_at'] + '"')
    if any(e['logName'].endswith('/run.googleapis.com%2Frequests') for e in entries):
        raise ValueError('REQUEST_METADATA_RETAINED')
    wanted = {r['request_id'] for r in evidence['responses'].values()}
    samples = []
    for entry in entries:
        payload = entry.get('jsonPayload')
        if payload is None:
            try:
                payload = json.loads(entry.get('textPayload', ''))
            except ValueError:
                continue
        if not isinstance(payload, dict) or payload.get('request_id') not in wanted:
            continue
        if set(payload) != {'request_id', 'endpoint', 'status', 'duration_ms'}:
            raise ValueError('UNEXPECTED_LOG_FIELDS')
        samples.append(payload)
    if {s['request_id'] for s in samples} != wanted:
        raise ValueError('SMOKE_LOGS_NOT_YET_VISIBLE')
    result = {'automatic_request_logs_retained': 0, 'sanitized_logs': samples}
    record('active-snapshot-logs.json', result)
    print(json.dumps(result))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('preflight', 'smoke', 'logs'))
    args = parser.parse_args()
    try:
        if args.operation == 'preflight':
            expected = baseline()
            result = {'safety': safety(Cloud()), 'baseline': project_mobile(expected)}
            record('activation-cloud-preflight.json', result)
            print(json.dumps(result))
        elif args.operation == 'smoke':
            smoke()
        else:
            logs()
    except Exception as error:
        from cloud_common import CloudError
        print(json.dumps({'status': 'ACTIVE_SMOKE_FAILED', 'class': type(error).__name__,
                          'code': str(error) if isinstance(error, CloudError) else 'VALIDATION_ERROR'}))
        raise SystemExit(1)
