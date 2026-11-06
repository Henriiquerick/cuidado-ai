"""Manually reserve ONLY the first internal slot, without creating an Auth user.

Run in an interactive terminal only after the hook and Email Auth/SMTP gates pass.
Email input is hidden; no email/DSN/exception detail is printed or written to disk.
"""
import argparse
import getpass
import hashlib
import json
import re
import sys
import warnings

from cloud_common import ROOT
from publish_feedback_compatibility import admin
from apply_remote_accounts import MIGRATION, require


def normalize_email(value):
    if not isinstance(value,str):
        raise ValueError('INVALID_EMAIL')
    # Matches the SQL normalization (spaces only); don't rewrite dots or aliases.
    value = value.strip(' ').lower()
    if not 3 <= len(value) <= 254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',value):
        raise ValueError('INVALID_EMAIL')
    return value


def hidden_email():
    if not sys.stdin.isatty():
        raise ValueError('INTERACTIVE_TERMINAL_REQUIRED')
    with warnings.catch_warnings():
        warnings.simplefilter('error',getpass.GetPassWarning)
        first = normalize_email(getpass.getpass('Email do convite interno (oculto): '))
        second = normalize_email(getpass.getpass('Repita o email (oculto): '))
    require(first == second, 'EMAIL_CONFIRMATION_MISMATCH')
    return first


def reserve(conn,email):
    checksum = hashlib.sha256((ROOT/'supabase/migrations'/MIGRATION).read_bytes()).hexdigest()
    with conn.transaction():
        conn.execute('SELECT pg_advisory_xact_lock(214026,1)')
        require(conn.execute('SELECT sha256 FROM alpha_operations.migration_history WHERE name=%s',(MIGRATION,)).fetchone() == (checksum,), 'MIGRATION_HASH_MISMATCH')
        conn.execute('LOCK TABLE alpha_private.enrollments IN EXCLUSIVE MODE')
        require(conn.execute('SELECT count(*) FROM alpha_private.enrollments').fetchone() == (0,), 'INITIAL_INVITATION_ALREADY_EXISTS')
        conn.execute('INSERT INTO alpha_private.enrollments(slot,email_normalized,enabled) VALUES (1,%s,true)',(normalize_email(email),))
        require(conn.execute('SELECT slot,enabled,user_id IS NULL FROM alpha_private.enrollments').fetchall() == [(1,True,True)], 'INITIAL_INVITATION_MISMATCH')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--auth-gates-confirmed',action='store_true',
                        help='Human confirmation that private hook and Email Auth/SMTP are configured.')
    args = parser.parse_args()
    if not args.auth_gates_confirmed:
        parser.error('Complete hook and Email Auth/SMTP gates before reserving the internal invitation.')
    try:
        email = hidden_email()
        with admin() as conn:
            reserve(conn,email)
        email = None
        print(json.dumps({'status':'INTERNAL_INVITATION_RESERVED','slots_occupied':1,'auth_user_created':False}))
        return 0
    except (Exception,KeyboardInterrupt) as error:
        result = {'status':'INVITATION_NOT_CONFIRMED','exception_class':type(error).__name__,
                  'sqlstate':getattr(error,'sqlstate',None)}
        if isinstance(error,ValueError) and re.fullmatch('[A-Z_]+',str(error)):
            result['code'] = str(error)
        print(json.dumps(result))
        return 1


if __name__ == '__main__': raise SystemExit(main())
