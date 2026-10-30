"""Render a reviewable Cloud Run manifest locally; never builds or deploys."""
import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]


def manifest(image, reader_version, feedback_version, ca_version):
    # Bind this Alpha plan to its approved project/region and immutable image.
    if not re.fullmatch(r'us-east4-docker\.pkg\.dev/cuidado-ai/alpha/risk-api@sha256:[0-9a-f]{64}', image):
        raise ValueError('Expected the Alpha image in us-east4, pinned by SHA-256 digest.')
    for version in (reader_version, feedback_version, ca_version):
        if not re.fullmatch(r'[1-9][0-9]*', str(version)):
            raise ValueError('Secret versions must be explicit positive integers, never latest.')
    return {
        'apiVersion': 'serving.knative.dev/v1', 'kind': 'Service',
        'metadata': {
            'name': 'cuidado-ai-alpha', 'namespace': '316236777381',
            'labels': {'cloud.googleapis.com/location': 'us-east4'},
            'annotations': {
                'run.googleapis.com/ingress': 'all',
                'run.googleapis.com/invoker-iam-disabled': 'false',
                'run.googleapis.com/minScale': '0', 'run.googleapis.com/maxScale': '1',
            },
        },
        'spec': {
            'template': {
                'metadata': {'annotations': {
                    'autoscaling.knative.dev/minScale': '0', 'autoscaling.knative.dev/maxScale': '1',
                    'run.googleapis.com/cpu-throttling': 'true',
                    'run.googleapis.com/startup-cpu-boost': 'false',
                    'run.googleapis.com/execution-environment': 'gen2',
                }},
                'spec': {
                    'serviceAccountName': 'cuidado-ai-alpha-runtime@cuidado-ai.iam.gserviceaccount.com',
                    'containerConcurrency': 8, 'timeoutSeconds': 20,
                    'containers': [{
                        'image': image,
                        'ports': [{'name': 'http1', 'containerPort': 8080}],
                        'resources': {'limits': {'cpu': '1', 'memory': '512Mi'}},
                        'env': [
                            {'name': 'RISK_READER_DATABASE_URL', 'valueFrom': {'secretKeyRef': {
                                'name': 'cuidado-ai-alpha-reader-dsn', 'key': str(reader_version)}}},
                            {'name': 'FEEDBACK_DATABASE_URL', 'valueFrom': {'secretKeyRef': {
                                'name': 'cuidado-ai-alpha-feedback-dsn', 'key': str(feedback_version)}}},
                        ],
                        'volumeMounts': [{'name': 'supabase-ca', 'mountPath': '/var/run/secrets/supabase'}],
                        # Liveness must not restart a healthy process just because
                        # an intentionally inactive snapshot makes /ready return 503.
                        'startupProbe': {'httpGet': {'path': '/health', 'port': 8080},
                                         'periodSeconds': 5, 'timeoutSeconds': 2, 'failureThreshold': 12},
                        'livenessProbe': {'httpGet': {'path': '/health', 'port': 8080},
                                          'periodSeconds': 30, 'timeoutSeconds': 2, 'failureThreshold': 3},
                    }],
                    'volumes': [{'name': 'supabase-ca', 'secret': {
                        'secretName': 'cuidado-ai-alpha-supabase-ca',
                        'items': [{'key': str(ca_version), 'path': 'prod-ca-2021.crt'}],
                    }}],
                },
            },
            'traffic': [{'latestRevision': True, 'percent': 100}],
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', required=True)
    parser.add_argument('--reader-version', required=True)
    parser.add_argument('--feedback-version', required=True)
    parser.add_argument('--ca-version', required=True)
    args = parser.parse_args()
    try:
        value = manifest(args.image, args.reader_version, args.feedback_version, args.ca_version)
    except ValueError as error:
        parser.error(str(error))
    output = ROOT / 'data-pipeline/local/alpha/cloud-run-service.json'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')
    print('Rendered data-pipeline/local/alpha/cloud-run-service.json. No cloud operation performed.')


if __name__ == '__main__':
    main()
