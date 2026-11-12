"""Three app-only cold launches. Never save logcat text or device identifiers."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import time

PACKAGE = 'com.cuidadoai.app'


def verify():
    adb = Path(os.environ['LOCALAPPDATA']) / 'Android/Sdk/platform-tools/adb.exe'

    def call(*args, allow_failure=False):
        result = subprocess.run([str(adb), *args], capture_output=True, timeout=60)
        if result.returncode and not allow_failure:
            raise ValueError('ADB_STARTUP_CHECK_FAILED')
        return result.stdout.decode('utf-8', errors='replace')

    if sum(line.endswith('\tdevice') for line in call('devices').splitlines()) != 1:
        raise ValueError('ONE_AUTHORIZED_DEVICE_REQUIRED')
    uid = re.search(r'uid:(\d+)', call('-d', 'shell', 'cmd', 'package', 'list', 'packages', '-U', PACKAGE))
    if not uid:
        raise ValueError('APP_UID_NOT_FOUND')
    outcomes = []
    for attempt in range(1, 4):
        call('-d', 'shell', 'am', 'force-stop', PACKAGE)
        since = call('-d', 'shell', 'date', '+%s').strip()
        launched = call('-d', 'shell', 'am', 'start', '-W', '-n', PACKAGE + '/.MainActivity')
        time.sleep(7)
        alive = bool(call('-d', 'shell', 'pidof', PACKAGE, allow_failure=True).strip())
        # Crash buffer only, restricted to this app UID and this attempt's time.
        crash = call('-d', 'logcat', '-b', 'crash', '-d', '-v', 'epoch', '--uid=' + uid[1], '-T', since + '.000')
        markers = {name: name in crash for name in ('InitializationProvider', 'WorkDatabase', 'FATAL EXCEPTION')}
        activity = call('-d', 'shell', 'dumpsys', 'activity', PACKAGE)
        visible = bool(re.search(r'mResumed=true|state=RESUMED|mState=RESUMED', activity))
        outcome = {'attempt': attempt, 'activity_start_ok': 'Status: ok' in launched,
                   'alive_after_7_seconds': alive, 'resumed_activity': visible,
                   'crash_buffer_empty': not crash.strip(), 'crash_markers': markers}
        outcomes.append(outcome)
        if not (outcome['activity_start_ok'] and alive and visible and outcome['crash_buffer_empty']):
            break
    return {'attempts': outcomes, 'passed': len(outcomes) == 3 and all(
        row['activity_start_ok'] and row['alive_after_7_seconds'] and row['resumed_activity']
        and row['crash_buffer_empty'] for row in outcomes), 'home_visual_review': 'PENDING_USER'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    try:
        evidence = verify()
        args.output.write_text(json.dumps(evidence, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(evidence))
        raise SystemExit(0 if evidence['passed'] else 1)
    except Exception as error:
        print(json.dumps({'status': 'STOP', 'exception_class': type(error).__name__,
                          'code': str(error) if isinstance(error, ValueError) else 'STARTUP_CHECK_FAILED'}))
        raise SystemExit(1)
