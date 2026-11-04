"""Controlled invoker opening and synthetic preview checks; never deploys a revision."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
import time

import psycopg

from alpha_api.app import create_app
from cloud_common import Cloud, LOCAL, ROOT, PROJECT, REGION, gcloud, record
from deploy_private import request
from risk_http.mobile_projection import project_mobile
from smoke_active_snapshot import POINT, baseline, digest, safety
from verify_private_deploy import log_entries

SERVICE_ARGS = ['cuidado-ai-alpha', '--project=' + PROJECT, '--region=' + REGION]
ROUTES = [('/health', ['GET']), ('/ready', ['GET']),
          ('/v1/feedback', ['POST']), ('/v1/risk/location', ['POST'])]


def bindings(policy):
    return sorted((b | {'members': sorted(b['members'])} for b in policy.get('bindings', [])),
                  key=lambda b: json.dumps(b, sort_keys=True))


def public_bindings(policy):
    result = json.loads(json.dumps(policy.get('bindings', [])))
    for binding in result:
        if binding['role'] == 'roles/run.invoker' and 'condition' not in binding:
            binding['members'] = sorted(set(binding['members']) | {'allUsers'})
            break
    else:
        result.append({'role': 'roles/run.invoker', 'members': ['allUsers']})
    return bindings({'bindings': result})


def state(cloud):
    service = gcloud(['run', 'services', 'describe', *SERVICE_ARGS])
    policy = gcloud(['run', 'services', 'get-iam-policy', *SERVICE_ARGS])
    project = cloud.request('POST', f'https://cloudresourcemanager.googleapis.com/v1/projects/{PROJECT}:getIamPolicy', {})
    sinks = cloud.request('GET', f'https://logging.googleapis.com/v2/projects/{PROJECT}/sinks').get('sinks', [])
    return {'url': service['status']['url'], 'revision': service['status']['latestReadyRevisionName'],
            'spec_sha256': digest(service['spec']), 'annotations_sha256': digest(service['metadata']['annotations']),
            'logging_policy_sha256': digest(sinks), 'service_policy': policy, 'project_policy_sha256': digest(project)}


def unchanged(before, after):
    for key in ('url', 'revision', 'spec_sha256', 'annotations_sha256', 'logging_policy_sha256', 'project_policy_sha256'):
        if before[key] != after[key]:
            raise ValueError('UNEXPECTED_CLOUD_CHANGE')


def open_invocation():
    audit = json.loads((LOCAL / 'build-context-audit.json').read_text())
    if any(hashlib.sha256((ROOT / p).read_bytes()).hexdigest() != value for p, value in audit['source_files'].items()):
        raise ValueError('DEPLOYED_SOURCE_MISMATCH')
    routes = sorted((r.path, sorted(r.methods)) for r in create_app(object(), object()).routes)
    if routes != ROUTES:
        raise ValueError('UNEXPECTED_ROUTES')
    cloud = Cloud()
    private = safety(cloud)  # Includes scale, digest, revision, IAM and logging guardrails.
    before = state(cloud)
    gcloud(['run', 'services', 'add-iam-policy-binding', *SERVICE_ARGS,
            '--member=allUsers', '--role=roles/run.invoker'])
    after = state(cloud)
    unchanged(before, after)
    if bindings(after['service_policy']) != public_bindings(before['service_policy']):
        raise ValueError('UNEXPECTED_IAM_CHANGE')
    evidence = {'opened_at': datetime.now(timezone.utc).isoformat(), 'routes': routes,
                'source_matches_deployed_image': True, 'private_preflight': private,
                'iam_diff': {'resource': 'cuidado-ai-alpha', 'added_member': 'allUsers', 'role': 'roles/run.invoker'},
                'before': before, 'after': after, 'only_invoker_binding_changed': True}
    record('public-opening.json', evidence)
    print(json.dumps({k: v for k, v in evidence.items() if k not in ('before', 'after')}))


def public_state():
    expected = json.loads((LOCAL / 'public-opening.json').read_text())['after']
    actual = state(Cloud())
    unchanged(expected, actual)
    if bindings(actual['service_policy']) != bindings(expected['service_policy']):
        raise ValueError('IAM_CHANGED_AFTER_OPENING')
    return actual


def timed(url, path, body=None, token=None):
    started = time.perf_counter()
    response = request(url, path, token=token, body=body)
    response['roundtrip_ms'] = round((time.perf_counter() - started) * 1000, 2)
    return response


def smoke():
    current = public_state()
    url = current['url']
    started = datetime.now(timezone.utc).isoformat()
    responses = {name: timed(url, path, body) for name, path, body in (
        ('health', '/health', None), ('ready', '/ready', None),
        ('risk', '/v1/risk/location', {'latitude': POINT[0], 'longitude': POINT[1]}))}
    for name, expected in [('health', {'status': 'ALIVE'}), ('ready', {'status': 'READY'}),
                           ('risk', project_mobile(baseline()))]:
        if responses[name]['http_status'] != 200 or responses[name]['body'] != expected:
            raise ValueError('PUBLIC_BASELINE_MISMATCH')
    rejected = {path: timed(url, path) for path in (
        '/docs', '/redoc', '/openapi.json', '/admin', '/debug', '/migrations', '/activate', '/load', '/sql', '/secrets')}
    if any(r['http_status'] != 404 for r in rejected.values()):
        raise ValueError('UNEXPECTED_PUBLIC_ROUTE')
    get_location = timed(url, '/v1/risk/location')
    if get_location['http_status'] != 405:
        raise ValueError('LOCATION_GET_NOT_DISABLED')
    unchanged(current, public_state())
    result = {'started_at': started, 'url': url, 'iam_token_used': False, 'responses': responses,
              'baseline_exact_match': True, 'rejected_routes': rejected, 'location_get': get_location}
    record('public-smoke.json', result)
    print(json.dumps(result))


def feedback(authenticated=False):
    url = (safety(Cloud()) if authenticated else public_state())['url']
    token = gcloud(['auth', 'print-identity-token'], plain=True) if authenticated else None
    started = datetime.now(timezone.utc).isoformat()
    version = '0.0.0-' + datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')
    payload = {'helpful': True, 'reason_code': 'USEFUL', 'platform': 'android',
               'app_version': version, 'assessment_status': 'ASSESSMENT_AVAILABLE'}
    with psycopg.connect(os.environ['RISK_ALPHA_ADMIN_DSN'], autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute('SELECT count(*) FROM feedback_private.product_feedback WHERE app_version=%s', (version,))
            if cur.fetchone()[0] != 0:
                raise ValueError('SYNTHETIC_VERSION_COLLISION')
        responses = {}
        try:
            for name, body, status in (
                ('positive', payload, 201),
                ('negative', payload | {'helpful': False, 'reason_code': 'MAP_UNHELPFUL', 'comment': '  Mais detalhes no mapa.  '}, 201),
                ('empty_comment', payload | {'comment': ' \n '}, 201),
                ('maximum_comment', payload | {'comment': 'z' * 500}, 201),
                ('invalid_boolean', payload | {'helpful': 'yes'}, 400),
                ('invalid_reason', payload | {'reason_code': 'INVALID'}, 400),
                ('oversized_comment', payload | {'comment': 'z' * 501}, 400),
                ('html_comment', payload | {'comment': '<b>text</b>'}, 400),
                ('unexpected_identifier', payload | {'device_id': 'synthetic'}, 400)):
                responses[name] = timed(url, '/v1/feedback', body, token)
                if responses[name]['http_status'] != status:
                    raise ValueError('FEEDBACK_STATUS_MISMATCH')
            with conn.cursor() as cur:
                cur.execute('SELECT helpful, reason_code, comment FROM feedback_private.product_feedback WHERE app_version=%s ORDER BY helpful, comment NULLS FIRST', (version,))
                if cur.fetchall() != [(False, 'MAP_UNHELPFUL', 'Mais detalhes no mapa.'),
                                       (True, 'USEFUL', None), (True, 'USEFUL', None), (True, 'USEFUL', 'z' * 500)]:
                    raise ValueError('FEEDBACK_RECONCILIATION_MISMATCH')
        finally:
            # Delete only this run's artificial version, never real user feedback.
            with conn.cursor() as cur:
                cur.execute('DELETE FROM feedback_private.product_feedback WHERE app_version=%s RETURNING feedback_id', (version,))
                deleted = len(cur.fetchall())
                cur.execute('SELECT count(*) FROM feedback_private.product_feedback WHERE app_version=%s', (version,))
                remaining = cur.fetchone()[0]
    result = {'started_at': started, 'responses': responses, 'synthetic_rows_removed': deleted,
              'synthetic_rows_remaining': remaining, 'free_text_supported': True}
    record('private-comment-feedback.json' if authenticated else 'public-feedback.json', result)
    print(json.dumps(result))


def logs():
    evidence = [json.loads((LOCAL / name).read_text()) for name in ('public-smoke.json', 'public-feedback.json')]
    start = min(e['started_at'] for e in evidence)
    wanted = {r['request_id'] for e in evidence for r in e['responses'].values()}
    entries = log_entries(Cloud(), 'resource.type="cloud_run_revision" AND resource.labels.service_name="cuidado-ai-alpha" AND timestamp>="' + start + '"')
    samples = []
    for entry in entries:
        if entry['logName'].endswith('/run.googleapis.com%2Frequests'):
            raise ValueError('REQUEST_METADATA_RETAINED')
        payload = entry.get('jsonPayload')
        if payload is None:
            try:
                payload = json.loads(entry.get('textPayload', ''))
            except ValueError:
                continue
        if isinstance(payload, dict) and payload.get('request_id') in wanted:
            if set(payload) != {'request_id', 'endpoint', 'status', 'duration_ms'}:
                raise ValueError('UNEXPECTED_LOG_FIELDS')
            samples.append(payload)
    if {s['request_id'] for s in samples} != wanted:
        raise ValueError('LOGS_NOT_YET_VISIBLE')
    result = {'automatic_request_logs_retained': 0, 'sanitized_logs': samples}
    record('public-smoke-logs.json', result)
    print(json.dumps(result))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('open', 'smoke', 'feedback', 'logs'))
    parser.add_argument('--authenticated', action='store_true', help='Validate feedback privately before opening IAM.')
    args = parser.parse_args()
    try:
        if args.authenticated and args.operation != 'feedback':
            parser.error('--authenticated only applies to feedback')
        if args.operation == 'feedback':
            feedback(args.authenticated)
        else:
            {'open': open_invocation, 'smoke': smoke, 'logs': logs}[args.operation]()
    except Exception as error:
        print(json.dumps({'status': 'PREVIEW_VALIDATION_FAILED', 'class': type(error).__name__}))
        raise SystemExit(1)
