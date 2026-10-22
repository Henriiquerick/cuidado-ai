"""Local HTTP roundtrip versus service; uses only the dedicated reader credential."""

import argparse
from contextlib import closing
from datetime import datetime, timezone
from http.client import HTTPConnection
import io
import json
import logging
import math
import os
from pathlib import Path
import statistics
import sys
from threading import Thread
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from location_query.postgres import open_reader
from location_query.service import assess_location
from risk_http.application import Application
from risk_http.mobile_projection import project_mobile
from risk_http.server import LOGGER, Server

POINTS = ((-23.559, -46.615), (-23.5505, -46.6333), (0.0, 0.0))


def metrics(values):
    ordered = sorted(values)
    return {'requests': len(values), 'median_ms': statistics.median(values),
            'p95_ms': ordered[math.ceil(len(values) * .95) - 1], 'maximum_ms': max(values)}


def request(port, path):
    with closing(HTTPConnection('127.0.0.1', port, timeout=10)) as connection:
        connection.request('GET', path)
        response = connection.getresponse()
        return response.status, json.loads(response.read())


def run(count):
    app = Application.from_environment()
    records = io.StringIO()
    handler = logging.StreamHandler(records)
    previous_level = LOGGER.level
    LOGGER.setLevel(logging.INFO)
    LOGGER.addHandler(handler)
    try:
        with Server(app) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                if request(server.server_port, '/ready') != (200, {'status': 'READY'}):
                    raise ValueError('Benchmark requires an active snapshot and a working reader connection.')
                health = request(server.server_port, '/health')
                expected = [assess_location(*p, app.reader) for p in POINTS]
                if expected[0]['h3_cell'] != '88a8100c29fffff':
                    raise ValueError('Canonical H3 mapping mismatch.')
                if any(r['status'] not in ('ASSESSMENT_AVAILABLE', 'ASSESSMENT_PARTIAL', 'CELL_NOT_OBSERVED') for r in expected):
                    raise ValueError('Benchmark population unavailable.')
                warm, fresh, http = [], [], []
                with open_reader(os.environ['RISK_READER_DATABASE_URL']) as reader:
                    for p in POINTS:
                        assess_location(*p, reader)
                    for i in range(count):
                        start = perf_counter()
                        result = assess_location(*POINTS[i % len(POINTS)], reader)
                        warm.append((perf_counter() - start) * 1000)
                        if result != expected[i % len(POINTS)]:
                            raise ValueError('Snapshot changed or service response differs during benchmark.')
                for i in range(count):
                    lat, lon = POINTS[i % len(POINTS)]
                    start = perf_counter()
                    result = assess_location(lat, lon, app.reader)
                    fresh.append((perf_counter() - start) * 1000)
                    if result != expected[i % len(POINTS)]:
                        raise ValueError('Service response changed during benchmark.')
                    start = perf_counter()
                    status, body = request(server.server_port, f'/v1/risk/location?lat={lat}&lon={lon}')
                    http.append((perf_counter() - start) * 1000)
                    if status != 200 or body != project_mobile(result):
                        raise ValueError('HTTP response differs from service response.')
            finally:
                server.shutdown()
                thread.join()
    finally:
        LOGGER.removeHandler(handler)
        LOGGER.setLevel(previous_level)
    log_lines = [json.loads(line) for line in records.getvalue().splitlines()]
    for line in log_lines:
        if set(line) != {'request_id', 'status', 'duration_ms', 'snapshot_id'}:
            raise ValueError('Unexpected log field.')
    for secret in ('-23.559', '-46.615', 'lat=', 'lon=', 'password', 'SELECT', os.environ['RISK_READER_DATABASE_URL']):
        if secret in records.getvalue():
            raise ValueError('Sensitive data found in logs.')
    return {'measured_at': datetime.now(timezone.utc).isoformat(), 'requests_per_scenario': count,
            'service_reused_db_connection': metrics(warm), 'service_new_db_connection': metrics(fresh),
            'http_roundtrip_new_connections': metrics(http), 'health': {'http_status': health[0], 'body': health[1]},
            'readiness': {'http_status': 200, 'body': {'status': 'READY'}},
            'example': {'request': 'GET /v1/risk/location?lat=-23.559&lon=-46.615',
                        'http_status': 200, 'response': project_mobile(expected[0])},
            'logs_checked': len(log_lines), 'example_log': log_lines[0]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--requests', type=int, default=100)
    parser.add_argument('--output', type=Path, default=ROOT / 'data/processed/query/http_benchmark.json')
    args = parser.parse_args()
    if not 1 <= args.requests <= 1000:
        parser.error('requests must be between 1 and 1000')
    result = run(args.requests)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == '__main__':
    main()
