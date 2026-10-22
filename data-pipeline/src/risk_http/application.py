"""HTTP policy without H3 conversion, SQL, model logic or owner credentials."""

from dataclasses import dataclass
import os
import re
from urllib.parse import parse_qs, urlsplit

import psycopg

from location_query.postgres import READER_ROLE, open_reader
from location_query.service import assess_location
from risk_http.mobile_projection import project_mobile

HTTP_STATUS = {'ASSESSMENT_AVAILABLE': 200, 'ASSESSMENT_PARTIAL': 200,
               'CELL_NOT_OBSERVED': 200, 'INVALID_LOCATION': 400, 'NO_ACTIVE_SNAPSHOT': 503}
NUMBER = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?\Z')
ROUTES = {'/v1/risk/location', '/health', '/ready'}


class DatabaseReader:
    """One short-lived, verified read-only connection per lookup; no shared cursor."""
    def __init__(self, dsn):
        try:
            options = psycopg.conninfo.conninfo_to_dict(dsn)
        except psycopg.Error:
            raise ValueError('Invalid reader connection configuration.') from None
        if options.get('user') != READER_ROLE:
            raise ValueError('Connection must explicitly name the dedicated reader role.')
        self._dsn = dsn

    def lookup(self, cell):
        with open_reader(self._dsn) as reader:
            return reader.lookup(cell)


def parse_origins(value):
    origins = frozenset(part.strip() for part in value.split(',') if part.strip())
    for origin in origins:
        parsed = urlsplit(origin)
        if ('*' in origin or any(c.isspace() for c in origin)
                or parsed.scheme not in ('http', 'https') or not parsed.hostname
                or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment):
            raise ValueError('CORS origins must be explicit http(s) origins, without paths or wildcards.')
        try:
            parsed.port
        except ValueError:
            raise ValueError('Invalid CORS origin port.') from None
    return origins


def coordinates(query):
    """Parse only HTTP numeric syntax; geographic bounds belong to the service."""
    try:
        params = parse_qs(query, keep_blank_values=True, strict_parsing=True, max_num_fields=2)
        if set(params) != {'lat', 'lon'} or any(len(v) != 1 for v in params.values()):
            return None, None
        values = [params[key][0] for key in ('lat', 'lon')]
        if any(len(v) > 64 or not NUMBER.fullmatch(v) for v in values):
            return None, None
        return tuple(float(v) for v in values)
    except ValueError:
        return None, None


@dataclass(frozen=True)
class Response:
    http_status: int
    body: dict | None
    status: str
    snapshot_id: str | None = None
    headers: tuple = ()


def error_response(http_status, code):
    return Response(http_status, {'error': {'code': code}}, code)


class Application:
    def __init__(self, reader, allowed_origins=frozenset()):
        self.reader = reader
        self.allowed_origins = allowed_origins

    @classmethod
    def from_environment(cls):
        dsn = os.environ.get('RISK_READER_DATABASE_URL')
        if not dsn:
            raise ValueError('RISK_READER_DATABASE_URL is required.')
        return cls(DatabaseReader(dsn), parse_origins(os.environ.get('RISK_HTTP_ALLOWED_ORIGINS', '')))

    def dispatch(self, method, target, headers):
        if len(target) > 2048:
            return error_response(414, 'REQUEST_TOO_LONG')
        try:
            parsed = urlsplit(target)
        except ValueError:
            return error_response(400, 'INVALID_REQUEST')
        if parsed.scheme or parsed.netloc or parsed.fragment:
            return error_response(400, 'INVALID_REQUEST')
        if parsed.path not in ROUTES:
            return error_response(404, 'NOT_FOUND')
        origin = headers.get('Origin')
        if origin is not None and origin not in self.allowed_origins:
            return error_response(403, 'ORIGIN_NOT_ALLOWED')
        cors = (('Access-Control-Allow-Origin', origin), ('Vary', 'Origin')) if origin else (('Vary', 'Origin'),)
        if method == 'OPTIONS':
            if (not origin or headers.get('Access-Control-Request-Method') != 'GET'
                    or headers.get('Access-Control-Request-Headers', '').lower() not in ('', 'accept')):
                return error_response(403, 'PREFLIGHT_NOT_ALLOWED')
            return Response(204, None, 'PREFLIGHT_ALLOWED', headers=cors + (
                ('Access-Control-Allow-Methods', 'GET'), ('Access-Control-Allow-Headers', 'Accept')))
        if method != 'GET':
            return Response(405, {'error': {'code': 'METHOD_NOT_ALLOWED'}}, 'METHOD_NOT_ALLOWED',
                            headers=cors + (('Allow', 'GET, OPTIONS'),))
        if headers.get('Transfer-Encoding') or headers.get('Content-Length', '0') != '0':
            return error_response(400, 'BODY_NOT_ALLOWED')
        try:
            if parsed.path == '/health':
                response = Response(200, {'status': 'ALIVE'}, 'ALIVE')
            elif parsed.path == '/ready':
                # A synthetic fixed point probes DB + active metadata through the
                # same restricted service; an unobserved cell still means ready.
                result = assess_location(0.0, 0.0, self.reader)
                ready = result['status'] != 'NO_ACTIVE_SNAPSHOT'
                code = 'READY' if ready else 'NOT_READY'
                response = Response(200 if ready else 503, {'status': code}, code, result['snapshot_id'])
            else:
                lat, lon = coordinates(parsed.query)
                result = assess_location(lat, lon, self.reader)
                response = Response(HTTP_STATUS[result['status']], project_mobile(result),
                                    result['status'], result['snapshot_id'])
        except psycopg.Error:
            # Details can contain DSNs, private relation names or server messages.
            code = 'NOT_READY' if parsed.path == '/ready' else 'SERVICE_UNAVAILABLE'
            response = (Response(503, {'status': code}, code) if parsed.path == '/ready'
                        else error_response(503, code))
        except Exception:
            # Fail closed; record the failure category without leaking exception
            # text/traceback. Unexpected failures remain HTTP 500, never missing data.
            response = error_response(500, 'INTERNAL_ERROR')
        return Response(response.http_status, response.body, response.status, response.snapshot_id,
                        response.headers + cors)
