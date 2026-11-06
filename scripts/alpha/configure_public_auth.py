"""Interactive public Auth setup; preserve all unrelated mobile environment values."""
import getpass
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import warnings

from cloud_common import ROOT, LOCAL
from probe_remote_auth import PROJECT_URL, PUBLIC_NAMES, validate_public_config, request


def render_environment(original, key):
    validate_public_config(PROJECT_URL,key)
    text = original.decode('utf-8-sig')
    newline = '\r\n' if '\r\n' in text else '\n'
    retained = []
    for line in text.splitlines(keepends=True):
        name, separator, _ = line.partition('=')
        if separator and name.strip().removeprefix('export ').strip() in PUBLIC_NAMES:
            continue
        retained.append(line)
    result = ''.join(retained)
    if result and not result.endswith(('\r','\n')):
        result += newline
    result += f'{PUBLIC_NAMES[0]}={PROJECT_URL}{newline}{PUBLIC_NAMES[1]}={key}{newline}'
    return result.encode('utf-8')


def main():
    temporary = None
    try:
        if not sys.stdin.isatty():
            raise ValueError('INTERACTIVE_TERMINAL_REQUIRED')
        with warnings.catch_warnings():
            warnings.simplefilter('error',getpass.GetPassWarning)
            key = getpass.getpass('Publishable key do Supabase Alpha (oculta): ')
        validate_public_config(PROJECT_URL,key)
        # Fixed project HTTPS URL, no redirects, never dump response/credentials.
        status, settings = request(PROJECT_URL,key,'/auth/v1/settings')
        if status != 200 or not isinstance(settings,dict) or not isinstance(settings.get('external'),dict):
            raise ValueError('PUBLIC_AUTH_ACCESS_VALIDATION_FAILED')
        path = ROOT/'mobile/.env.local'
        original = path.read_bytes() if path.exists() else b''
        content = render_environment(original,key)
        LOCAL.mkdir(parents=True,exist_ok=True)
        # Same workspace volume; temp file is under the existing ignored local directory.
        with tempfile.NamedTemporaryFile(dir=LOCAL,prefix='public-auth-',suffix='.tmp',delete=False) as file:
            temporary = Path(file.name)
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        if (path.read_bytes() if path.exists() else b'') != original:
            raise ValueError('ENVIRONMENT_CHANGED_CONCURRENTLY')
        os.replace(temporary,path)
        temporary = None
        key = content = original = None
        print('PUBLIC_AUTH_CONFIGURED: project access validated; two public settings saved in mobile/.env.local. Existing Maps/API settings preserved. No signup attempted.')
        return 0
    except (Exception,KeyboardInterrupt) as error:
        result = {'status':'PUBLIC_AUTH_SETUP_NOT_CONFIRMED','exception_class':type(error).__name__}
        if isinstance(error,ValueError) and re.fullmatch('[A-Z_]+',str(error)):
            result['code'] = str(error)
        print(json.dumps(result))
        return 1
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


if __name__ == '__main__': raise SystemExit(main())
