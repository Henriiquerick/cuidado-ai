"""Cloud helpers: credentials stay in process memory, never command arguments/logs."""
import json
import os
from pathlib import Path
import subprocess
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
PROJECT = 'cuidado-ai'
NUMBER = '316236777381'
REGION = 'us-east4'
RUNTIME = f'cuidado-ai-alpha-runtime@{PROJECT}.iam.gserviceaccount.com'
LOCAL = ROOT / 'data-pipeline/local/alpha'


class CloudError(RuntimeError):
    pass


def gcloud(args, *, plain=False, input_bytes=None):
    env = os.environ.copy()
    env['CLOUDSDK_PYTHON'] = str(ROOT / 'data-pipeline/.venv-spatial/Scripts/python.exe')
    env['CLOUDSDK_CORE_DISABLE_USAGE_REPORTING'] = 'true'
    command = [str(ROOT / 'data-pipeline/local/tools/google-cloud-sdk/bin/gcloud.cmd'),
               *args, '--quiet']
    if not plain:
        command.append('--format=json')
    result = subprocess.run(command, input=input_bytes, capture_output=True, env=env, timeout=600)
    if result.returncode:
        # stderr can include the account address or secret-related provider data.
        raise CloudError('GCLOUD_FAILED_' + '_'.join(args[:2]) + '_' + str(result.returncode))
    text = result.stdout.decode('utf-8').strip()
    return text if plain else json.loads(text or '{}')


class Cloud:
    def __init__(self):
        self.token = gcloud(['auth', 'print-access-token'], plain=True)

    def request(self, method, url, body=None, *, missing_ok=False):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(url, data=data, method=method, headers={
            'Authorization': 'Bearer ' + self.token, 'Content-Type': 'application/json',
            'X-Goog-User-Project': PROJECT,
        })
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                raw = response.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as error:
            if error.code == 404 and missing_ok:
                return None
            # No provider message or request body is emitted.
            raise CloudError(f'HTTP_{error.code}_{method}') from None


def record(name, value):
    LOCAL.mkdir(parents=True, exist_ok=True)
    (LOCAL / name).write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')


def secret_url(name):
    return f'https://secretmanager.googleapis.com/v1/projects/{PROJECT}/secrets/{name}'
