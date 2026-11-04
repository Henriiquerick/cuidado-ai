"""Authorized Sprint 2.7 rollout. Explicit stages; never retries builds or rolls back."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from urllib.parse import urlsplit

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from cloud_common import LOCAL, ROOT, PROJECT, REGION, RUNTIME, Cloud, CloudError, gcloud
from activate_approved_snapshot import inspect, AUTHORIZED_ID
from prepare_supabase import approved_bundle, apply_migrations, MIGRATIONS
from validate_supabase_connection import main as validate_admin
from alpha_api.feedback import LEGACY_REASONS, POSITIVE_REASONS, NEGATIVE_REASONS

RELEASE = LOCAL / 'sprint27-compatibility'
MIGRATION = '20261103000100_feedback_reason_taxonomy.sql'


def now():
    return datetime.now(timezone.utc).isoformat()


def save(name, value):
    RELEASE.mkdir(parents=True, exist_ok=True)
    (RELEASE / name).write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')


def load(name):
    return json.loads((RELEASE / name).read_text(encoding='utf-8'))


def hash_value(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def admin():
    if validate_admin():
        raise ValueError('ADMIN_VALIDATION_FAILED')
    conn = psycopg.connect(os.environ['RISK_ALPHA_ADMIN_DSN'], autocommit=True,
                           connect_timeout=10, prepare_threshold=None)
    conn.execute('SET extra_float_digits = 3')
    conn.execute("SET statement_timeout = '120s'")
    conn.execute("SET lock_timeout = '10s'")
    return conn


def feedback_hashes(conn):
    # Contents remain in PostgreSQL; IDs/hashes stay in memory, never in output.
    return dict(conn.execute("SELECT feedback_id::text, md5((to_jsonb(f) - 'taxonomy_version')::text) FROM feedback_private.product_feedback f").fetchall())


def snapshot(conn, bundle):
    with conn.cursor(row_factory=dict_row) as cursor:
        summary, metadata = inspect(cursor, bundle, active=True)
    if summary['cells'] != 1475 or summary['sample_events'] != 87493 or summary['snapshot_id'] != AUTHORIZED_ID:
        raise ValueError('UNAPPROVED_COUNTS_OR_SNAPSHOT')
    return summary, metadata


def cloud_state():
    from validate_public_preview import bindings
    cloud = Cloud()
    original_request = cloud.request
    def contextual_request(method, url, body=None, **kwargs):
        try:
            return original_request(method, url, body, **kwargs)
        except CloudError as error:
            raise CloudError(urlsplit(url).hostname + '_' + str(error)) from None
    cloud.request = contextual_request
    service = gcloud(['run', 'services', 'describe', 'cuidado-ai-alpha', '--project=' + PROJECT, '--region=' + REGION])
    spec = service['spec']['template']['spec']
    limits = spec['containers'][0]['resources']['limits']
    annotations = service['metadata']['annotations']
    rev = service['spec']['template']['metadata']['annotations']
    if (spec['serviceAccountName'] != RUNTIME or spec['containerConcurrency'] != 8 or spec['timeoutSeconds'] != 20
        or limits.get('cpu') not in ('1', '1000m') or limits.get('memory') != '512Mi'
        or annotations.get('run.googleapis.com/maxScale') != '1' or annotations.get('run.googleapis.com/minScale', '0') != '0'
        or rev.get('autoscaling.knative.dev/maxScale') != '1' or rev.get('autoscaling.knative.dev/minScale', '0') != '0'
        or annotations.get('run.googleapis.com/invoker-iam-disabled', 'false') != 'false'):
        raise ValueError('RUNTIME_GUARDRAIL_MISMATCH')
    policy = gcloud(['run', 'services', 'get-iam-policy', 'cuidado-ai-alpha', '--project=' + PROJECT, '--region=' + REGION])
    project = cloud.request('POST', f'https://cloudresourcemanager.googleapis.com/v1/projects/{PROJECT}:getIamPolicy', {})
    sinks = cloud.request('GET', f'https://logging.googleapis.com/v2/projects/{PROJECT}/sinks').get('sinks', [])
    if not sinks or any(s['name'] != '_Required' and not any(e['name'] == 'cuidado-ai-alpha-request-metadata' and not e.get('disabled') for e in s.get('exclusions', [])) for s in sinks):
        raise ValueError('REQUEST_LOG_EXCLUSION_MISSING')
    billing = gcloud(['billing', 'projects', 'describe', PROJECT])
    budgets = gcloud(['billing', 'budgets', 'list', '--billing-account=' + billing['billingAccountName'].split('/')[-1], '--billing-project=' + PROJECT])
    matches = [b for b in budgets if b['displayName'] == 'cuidado-ai-alpha-preventivo']
    if len(matches) != 1:
        raise ValueError('BUDGET_NOT_UNIQUE')
    budget = matches[0]
    amount = budget['amount']['specifiedAmount']
    if amount.get('currencyCode') != 'BRL' or amount.get('units') != '10' or int(amount.get('nanos', 0)) != 0:
        raise ValueError('BUDGET_CHANGED')
    secrets = {}
    for name in ('cuidado-ai-alpha-reader-dsn', 'cuidado-ai-alpha-feedback-dsn', 'cuidado-ai-alpha-supabase-ca'):
        endpoint = f'https://secretmanager.googleapis.com/v1/projects/{PROJECT}/secrets/{name}'
        versions = cloud.request('GET', endpoint + '/versions').get('versions', [])
        enabled = [v['name'].split('/')[-1] for v in versions if v['state'] == 'ENABLED']
        if enabled != ['1']:
            raise ValueError('SECRET_VERSION_CHANGED')
        secrets[name] = {'enabled_versions': enabled, 'policy_hash': hash_value(bindings(cloud.request('GET', endpoint + ':getIamPolicy')))}
    state = {'url': service['status']['url'], 'revision': service['status']['latestReadyRevisionName'],
        'service_iam_hash': hash_value(bindings(policy)), 'project_iam_hash': hash_value(bindings(project)),
        'logs_hash': hash_value(sinks), 'budget_hash': hash_value(budget), 'budget_brl': 10, 'secrets': secrets}
    return service, state


def build_submit():
    from build_runtime import prepare, provision_build_identity, BUILD_ACCOUNT
    load('database-validation.json')
    if (RELEASE / 'build-attempt.json').exists() or (RELEASE / 'build-submission.json').exists():
        raise ValueError('BUILD_ALREADY_ATTEMPTED_NO_RETRY_AUTHORIZED')
    service, state = cloud_state()
    previous = json.loads((LOCAL / 'feedback-comment-v1/deployment.json').read_text())
    if service['status']['latestReadyRevisionName'] != previous['revision'] or service['spec']['template']['spec']['containers'][0]['image'] != previous['digest']:
        raise ValueError('UNEXPECTED_BASELINE_REVISION')
    save('service-before.json', service)
    save('cloud-before.json', state)
    evidence = prepare(RELEASE)
    prior = gcloud(['builds', 'list', '--region=' + REGION, '--project=' + PROJECT, '--limit=100'])
    if any(b['status'] in ('QUEUED', 'WORKING', 'PENDING') for b in prior):
        raise ValueError('ANOTHER_BUILD_RUNNING')
    provision_build_identity()
    attempt = {'attempted_at': now(), 'authorized_builds': 1, 'automatic_retry_allowed': False,
               'prior_build_ids': [b['id'] for b in prior], 'source_sha256': evidence['source_sha256']}
    with (RELEASE / 'build-attempt.json').open('x', encoding='utf-8') as f:
        json.dump(attempt, f)
    result = gcloud(['builds', 'submit', '--no-source', '--config=' + str(RELEASE / 'cloud-build.json'),
                     '--region=' + REGION, '--project=' + PROJECT, '--async'])
    evidence['build_id'] = result['id']
    save('build-submission.json', evidence)
    print(json.dumps({'build_id': result['id'], 'region': REGION, 'machine': 'E2_STANDARD_2', 'timeout': '600s', 'retry_allowed': False}))


def build_status():
    from build_runtime import BUILD_ACCOUNT
    from verify_private_deploy import verify_audit_execution
    result = gcloud(['builds', 'describe', load('build-submission.json')['build_id'], '--region=' + REGION, '--project=' + PROJECT])
    if result['status'] in ('QUEUED', 'WORKING', 'PENDING'):
        print(json.dumps({'build_id': result['id'], 'status': result['status']}))
        return
    save('build-result.json', result)
    cloud = Cloud()
    account = f'https://iam.googleapis.com/v1/projects/{PROJECT}/serviceAccounts/{BUILD_ACCOUNT}'
    if cloud.request('GET', account, missing_ok=True) is not None:
        gcloud(['artifacts', 'repositories', 'remove-iam-policy-binding', 'alpha', '--location=' + REGION,
            '--project=' + PROJECT, '--member=serviceAccount:' + BUILD_ACCOUNT, '--role=roles/artifactregistry.writer'])
        gcloud(['projects', 'remove-iam-policy-binding', PROJECT, '--member=serviceAccount:' + BUILD_ACCOUNT,
            '--role=roles/logging.logWriter', '--condition=None'])
        cloud.request('DELETE', account)
    if cloud.request('GET', account, missing_ok=True) is not None:
        raise ValueError('BUILD_ACCOUNT_REMOVAL_NOT_YET_VISIBLE')
    for endpoint, method in [(f'https://artifactregistry.googleapis.com/v1/projects/{PROJECT}/locations/{REGION}/repositories/alpha:getIamPolicy','GET'),
                            (f'https://cloudresourcemanager.googleapis.com/v1/projects/{PROJECT}:getIamPolicy','POST')]:
        policy = cloud.request(method, endpoint, {} if method == 'POST' else None)
        if any(BUILD_ACCOUNT in member for b in policy.get('bindings', []) for member in b['members']):
            raise ValueError('TEMPORARY_BUILD_GRANT_REMAINS')
    save('build-cleanup.json', {'verified_at': now(), 'account_and_grants_removed': True})
    verify_audit_execution(result, load('cloud-build.json'))
    image = result['results']['images'][0]
    digest = image['name'].split(':')[0] + '@' + image['digest']
    save('verified-image.json', {'build_id': result['id'], 'digest': digest, 'actual_image_audit': 'PASS'})
    print(json.dumps({'build_id': result['id'], 'status': result['status'], 'digest': digest, 'account_and_grants_removed': True}))


def deploy():
    image = load('verified-image.json')
    service, before = cloud_state()
    if before != load('cloud-before.json') or service['spec'] != load('service-before.json')['spec']:
        raise ValueError('CLOUD_CHANGED_BEFORE_DEPLOY')
    save('deploy-attempt.json', {'started_at': now(), 'image': image['digest']})
    gcloud(['run', 'services', 'update', 'cuidado-ai-alpha', '--image=' + image['digest'], '--region=' + REGION, '--project=' + PROJECT])
    actual, after = cloud_state()
    old_spec = service['spec']['template']['spec']
    expected = json.loads(json.dumps(old_spec))
    expected['containers'][0]['image'] = image['digest']
    if actual['spec']['template']['spec'] != expected:
        raise ValueError('RUNTIME_SPEC_CHANGED_BEYOND_IMAGE')
    for key in before:
        if key != 'revision' and after[key] != before[key]:
            raise ValueError('CLOUD_POLICY_CHANGED')
    if actual['status']['latestCreatedRevisionName'] != actual['status']['latestReadyRevisionName']:
        raise ValueError('NEW_REVISION_NOT_READY')
    traffic = actual['status']['traffic']
    if len(traffic) != 1 or traffic[0].get('percent') != 100 or traffic[0].get('revisionName') != after['revision']:
        raise ValueError('UNEXPECTED_TRAFFIC_ALLOCATION')
    save('service-after.json', actual)
    save('cloud-after.json', after)
    evidence = {'deployed_at': now(), **image, **after, 'runtime_spec_except_image_unchanged': True}
    save('deployment.json', evidence)
    print(json.dumps(evidence))


def migrate():
    bundle = approved_bundle(LOCAL / 'approved-serving')
    with admin() as conn:
        with conn.transaction():
            conn.execute('SELECT pg_advisory_xact_lock(214026, 1)')
            names = {r[0] for r in conn.execute('SELECT name FROM alpha_operations.migration_history')}
            if names not in (set(MIGRATIONS[:-1]), set(MIGRATIONS)) or MIGRATIONS[-1] != MIGRATION:
                raise ValueError('ONLY_APPROVED_MIGRATION_MAY_BE_APPLIED')
            conn.execute('LOCK TABLE feedback_private.product_feedback IN SHARE ROW EXCLUSIVE MODE')
            before, metadata_before = snapshot(conn, bundle)
            feedback_before = feedback_hashes(conn)
            result = apply_migrations(conn)
            after, metadata_after = snapshot(conn, bundle)
            if (before != after or metadata_before != metadata_after or feedback_before != feedback_hashes(conn)):
                raise ValueError('EXISTING_DATA_CHANGED')
            if MIGRATION not in names:
                if conn.execute('SELECT count(*) FROM feedback_private.product_feedback WHERE taxonomy_version IS NOT NULL').fetchone()[0]:
                    raise ValueError('HISTORICAL_TAXONOMY_CHANGED')
            checks = conn.execute("SELECT conname,convalidated FROM pg_constraint WHERE conrelid='feedback_private.product_feedback'::regclass").fetchall()
            if not all(valid for _, valid in checks):
                raise ValueError('UNVALIDATED_FEEDBACK_CONSTRAINT')
        with conn.transaction():
            conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
            committed, metadata_committed = snapshot(conn, bundle)
            feedback_after = feedback_hashes(conn)
            if committed != before or metadata_committed != metadata_before or any(feedback_after.get(k) != v for k,v in feedback_before.items()):
                raise ValueError('POST_COMMIT_RECONCILIATION_FAILED')
    evidence = {'verified_at': now(), 'migration': MIGRATION, 'status': result['status'],
        'migration_sha256': result['sha256'][MIGRATION], 'before': before, 'after': committed,
        'snapshot_metadata': metadata_committed, 'existing_feedback_count': len(feedback_before),
        'existing_feedback_hash': hash_value(sorted(feedback_before.items())),
        'existing_feedback_unchanged': True, 'all_constraints_validated': True}
    save('migration.json', evidence)
    print(json.dumps(evidence))


def smoke():
    from validate_public_preview import timed
    from smoke_active_snapshot import baseline, POINT
    from risk_http.mobile_projection import project_mobile
    deployed = load('deployment.json')
    _, state = cloud_state()
    if state != load('cloud-after.json'):
        raise ValueError('CLOUD_CHANGED_BEFORE_SMOKE')
    started = now()
    url = deployed['url']
    responses = {name: timed(url, path, body) for name,path,body in (
        ('health', '/health', None), ('ready', '/ready', None),
        ('risk', '/v1/risk/location', {'latitude': POINT[0], 'longitude': POINT[1]}))}
    for name, expected in [('health', {'status': 'ALIVE'}), ('ready', {'status': 'READY'}), ('risk', project_mobile(baseline()))]:
        if responses[name]['http_status'] != 200 or responses[name]['body'] != expected:
            save('smoke-failure.json', {'started_at': started, 'responses': responses, 'failed_case': name})
            raise ValueError('REMOTE_BASELINE_MISMATCH')
    version = '0.0.0-' + datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')
    bundle = approved_bundle(LOCAL / 'approved-serving')
    with admin() as conn:
        original = feedback_hashes(conn)
        before, metadata = snapshot(conn, bundle)
        if conn.execute('SELECT count(*) FROM feedback_private.product_feedback WHERE app_version=%s', (version,)).fetchone()[0]:
            raise ValueError('SYNTHETIC_VERSION_COLLISION')
        try:
            for name, payload, valid, taxonomy in cases(version):
                responses[name] = timed(url, '/v1/feedback', payload)
                if responses[name]['http_status'] != (201 if valid else 400):
                    save('smoke-failure.json', {'started_at': started, 'responses': responses, 'failed_case': name})
                    raise ValueError('REMOTE_FEEDBACK_STATUS_MISMATCH')
                expected_body = {'status': 'RECEIVED'} if valid else {'error': {'code': 'INVALID_FEEDBACK'}}
                if responses[name]['body'] != expected_body:
                    raise ValueError('REMOTE_FEEDBACK_CONTRACT_MISMATCH')
            rows = conn.execute('SELECT helpful,reason_code,taxonomy_version,comment FROM feedback_private.product_feedback WHERE app_version=%s', (version,)).fetchall()
            expected = [(p['helpful'],p['reason_code'],t,'dicas claras' if t == 2 else None) for _,p,v,t in cases(version) if v]
            if sorted(rows, key=repr) != sorted(expected, key=repr):
                raise ValueError('REMOTE_FEEDBACK_CONTENT_MISMATCH')
        finally:
            with conn.transaction():
                removed = len(conn.execute('DELETE FROM feedback_private.product_feedback WHERE app_version=%s RETURNING feedback_id', (version,)).fetchall())
                remaining = conn.execute('SELECT count(*) FROM feedback_private.product_feedback WHERE app_version=%s', (version,)).fetchone()[0]
            save('http-synthetic-cleanup.json', {'removed': removed, 'remaining': remaining})
        current = feedback_hashes(conn)
        after, changed = snapshot(conn, bundle)
        if remaining or before != after or metadata != changed or any(current.get(k) != v for k,v in original.items()):
            raise ValueError('REMOTE_SMOKE_RECONCILIATION_FAILED')
    _, final_state = cloud_state()
    if final_state != state:
        raise ValueError('CLOUD_CHANGED_DURING_SMOKE')
    evidence = {'started_at': started, 'verified_at': now(), 'url': url, 'revision': deployed['revision'],
        'responses': responses, 'risk_baseline_exact_match': True, 'legacy_accepted': 14, 'v2_accepted': 14,
        'invalid_rejected': 4, 'synthetic_rows_removed': removed, 'synthetic_rows_remaining': remaining,
        'existing_feedback_unchanged': True, 'snapshot': after, 'apk_not_replaced': True, 'eas_build_not_started': True}
    save('remote-smoke.json', evidence)
    print(json.dumps(evidence))


def verify_logs():
    from verify_private_deploy import log_entries
    smoke_evidence = load('remote-smoke.json')
    cloud = Cloud()
    entries = log_entries(cloud, 'resource.type="cloud_run_revision" AND resource.labels.service_name="cuidado-ai-alpha" AND timestamp>="' + smoke_evidence['started_at'] + '"')
    wanted = {r['request_id'] for r in smoke_evidence['responses'].values()}
    samples = {}
    for entry in entries:
        if entry['logName'].endswith('/run.googleapis.com%2Frequests'):
            raise ValueError('AUTOMATIC_REQUEST_LOGS_RETAINED')
        payload = entry.get('jsonPayload')
        if payload is None:
            try:
                payload = json.loads(entry.get('textPayload', ''))
            except ValueError:
                continue
        if isinstance(payload, dict) and payload.get('request_id') in wanted:
            if set(payload) != {'request_id', 'endpoint', 'status', 'duration_ms'}:
                raise ValueError('UNEXPECTED_APPLICATION_LOG_FIELDS')
            samples[payload['request_id']] = payload
    if set(samples) != wanted:
        raise ValueError('SMOKE_LOGS_NOT_YET_VISIBLE')
    build = load('build-result.json')
    build_entries = log_entries(cloud, 'resource.type="build" AND resource.labels.build_id="' + build['id'] + '" AND timestamp>="' + build['startTime'] + '"')
    audit_stdout = any('"image_audit": "PASS"' in e.get('textPayload', '') or e.get('jsonPayload', {}).get('image_audit') == 'PASS' for e in build_entries)
    evidence = {'verified_at': now(), 'sanitized_logs': list(samples.values()), 'automatic_request_logs_retained': 0,
                'build_audit_execution_verified': True, 'build_audit_stdout_visible': audit_stdout,
                'warnings': [] if audit_stdout else ['BUILD_STDOUT_NOT_RETRIEVED; exact reviewed audit execution succeeded']}
    save('log-verification.json', evidence)
    print(json.dumps(evidence))


def cases(version):
    base = {'app_version': version, 'platform': 'android', 'assessment_status': 'ASSESSMENT_PARTIAL'}
    values = []
    for helpful in [True, False]:
        for reason in sorted(LEGACY_REASONS) + [None]:
            values.append((f'legacy_{helpful}_{reason}', base | {'helpful': helpful, 'reason_code': reason}, True, 1))
        for reason in sorted(POSITIVE_REASONS if helpful else NEGATIVE_REASONS) + [None]:
            values.append((f'v2_{helpful}_{reason}', base | {'helpful': helpful, 'reason_code': reason, 'taxonomy_version': 2, 'comment': '  dicas claras  '}, True, 2))
    for name, extra in [('incoherent_positive', {'helpful': True, 'reason_code': 'GUIDANCE_NOT_USEFUL'}),
                        ('incoherent_negative', {'helpful': False, 'reason_code': 'GUIDANCE_USEFUL'}),
                        ('unknown', {'helpful': True, 'reason_code': 'UNKNOWN'}),
                        ('legacy_declared_v2', {'helpful': True, 'reason_code': 'USEFUL'})]:
        values.append((name, base | {'taxonomy_version': 2} | extra, False, None))
    return values


def validate_database():
    from provision_runtime_credentials import existing_secret, CA
    load('migration.json')
    version = '0.0.0-' + datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')
    bundle = approved_bundle(LOCAL / 'approved-serving')
    outcomes = []
    with admin() as conn:
        before, metadata = snapshot(conn, bundle)
        original = feedback_hashes(conn)
        if conn.execute('SELECT count(*) FROM feedback_private.product_feedback WHERE app_version=%s', (version,)).fetchone()[0]:
            raise ValueError('SYNTHETIC_VERSION_COLLISION')
        secret_version, raw = existing_secret(Cloud(), 'cuidado-ai-alpha-feedback-dsn')
        options = psycopg.conninfo.conninfo_to_dict(raw.decode())
        raw = None
        if secret_version != '1' or options.get('sslmode') != 'verify-full' or options['user'].split('.')[0] != 'cuidado_ai_feedback_writer':
            raise ValueError('UNAPPROVED_WRITER_CONNECTION')
        options['sslrootcert'] = str(CA.resolve())
        try:
            with psycopg.connect(**options, autocommit=True, connect_timeout=10, prepare_threshold=None) as writer:
                if not writer.pgconn.ssl_in_use or writer.execute('SELECT current_user,session_user').fetchone() != ('cuidado_ai_feedback_writer', 'cuidado_ai_feedback_writer'):
                    raise ValueError('WRITER_IDENTITY_MISMATCH')
                for name, payload, valid, taxonomy in cases(version):
                    try:
                        with writer.transaction():
                            writer.execute('SELECT feedback_private.submit_feedback(%s)', (Jsonb(payload),))
                    except psycopg.errors.InvalidParameterValue:
                        if valid:
                            raise ValueError('VALID_DATABASE_PAYLOAD_REJECTED') from None
                    else:
                        if not valid:
                            raise ValueError('INVALID_DATABASE_PAYLOAD_ACCEPTED')
                    outcomes.append({'case': name, 'accepted': valid})
            rows = conn.execute('SELECT helpful,reason_code,taxonomy_version,comment FROM feedback_private.product_feedback WHERE app_version=%s', (version,)).fetchall()
            expected = [(p['helpful'],p['reason_code'],t,'dicas claras' if t == 2 else None) for _,p,v,t in cases(version) if v]
            if sorted(rows, key=repr) != sorted(expected, key=repr):
                raise ValueError('DATABASE_SYNTHETIC_CONTENT_MISMATCH')
        finally:
            options = None
            with conn.transaction():
                removed = len(conn.execute('DELETE FROM feedback_private.product_feedback WHERE app_version=%s RETURNING feedback_id', (version,)).fetchall())
        remaining = conn.execute('SELECT count(*) FROM feedback_private.product_feedback WHERE app_version=%s', (version,)).fetchone()[0]
        after, changed = snapshot(conn, bundle)
        current = feedback_hashes(conn)
        if remaining or before != after or metadata != changed or any(current.get(k) != v for k,v in original.items()):
            raise ValueError('DATABASE_VALIDATION_RECONCILIATION_FAILED')
    evidence = {'verified_at': now(), 'cases': outcomes, 'valid_legacy': 14, 'valid_v2': 14,
                'invalid_rejected': 4, 'synthetic_rows_removed': removed, 'synthetic_rows_remaining': remaining,
                'dedicated_writer_login': True, 'sslmode': 'verify-full', 'writer_secret_version': secret_version,
                'existing_feedback_unchanged': True, 'snapshot': after}
    save('database-validation.json', evidence)
    print(json.dumps(evidence))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    operations = {'migrate': migrate, 'validate-database': validate_database,
                  'build-submit': build_submit, 'build-status': build_status, 'deploy': deploy,
                  'smoke': smoke, 'verify-logs': verify_logs}
    parser.add_argument('operation', choices=list(operations))
    args = parser.parse_args()
    try:
        operations[args.operation]()
    except Exception as error:
        print(json.dumps({'status': 'ROLLOUT_STAGE_FAILED', 'operation': args.operation,
                          'class': type(error).__name__, 'sqlstate': getattr(error, 'sqlstate', None),
                          'code': str(error) if isinstance(error, (ValueError, CloudError)) else 'PROVIDER_ERROR'}))
        raise SystemExit(1)
