"""Bounded JSON transport. No request bodies, URLs or exception text in logs."""
import asyncio
import json
import logging
import time
import uuid
from collections import deque

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from location_query.service import assess_location
from risk_http.application import HTTP_STATUS
from risk_http.mobile_projection import project_mobile
from alpha_api.feedback import normalize_comment, valid_reason, infer_taxonomy

LOG = logging.getLogger('alpha')
LOG.setLevel(logging.INFO)
if not LOG.handlers:
    LOG.addHandler(logging.StreamHandler())
LOG.propagate = False
STATUSES = set(HTTP_STATUS)


def validate_feedback(value):
    fields = {'helpful', 'reason_code', 'app_version', 'platform', 'assessment_status'}
    if not isinstance(value, dict) or not fields <= set(value) or set(value) - fields - {'comment', 'taxonomy_version'}:
        raise ValueError('INVALID_FEEDBACK')
    if 'taxonomy_version' in value and value['taxonomy_version'] is None:
        raise ValueError('INVALID_FEEDBACK')
    if not valid_reason(value['helpful'], value['reason_code'], value.get('taxonomy_version')):
        raise ValueError('INVALID_FEEDBACK')
    if value['platform'] not in {'android', 'ios'} or value['assessment_status'] not in STATUSES:
        raise ValueError('INVALID_FEEDBACK')
    version = value['app_version']
    if not isinstance(version, str) or not 1 <= len(version) <= 32 or any(c not in '0123456789.-' for c in version):
        raise ValueError('INVALID_FEEDBACK')
    return value | {'comment': normalize_comment(value.get('comment')),
                    'taxonomy_version': value.get('taxonomy_version', infer_taxonomy(value['reason_code']))}


def create_app(reader=None, feedback=None):
    if reader is None or feedback is None:
        from alpha_api.database import RemoteReader, FeedbackWriter
        reader = reader or RemoteReader()
        feedback = feedback or FeedbackWriter()
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    hits = deque()

    @app.middleware('http')
    async def guard(request, call_next):
        start = time.monotonic()
        request_id = str(uuid.uuid4())
        endpoint = {'/v1/risk/location': 'location', '/v1/feedback': 'feedback',
                    '/health': 'health', '/ready': 'ready'}.get(request.url.path, 'unknown')
        try:
            while hits and start - hits[0] >= 60:
                hits.popleft()
            if request.scope.get('query_string'):
                response = JSONResponse({'error': {'code': 'QUERY_NOT_ALLOWED'}}, 400)
            elif endpoint not in {'health', 'ready'} and len(hits) >= 120:
                response = JSONResponse({'error': {'code': 'RATE_LIMITED'}}, 429)
            else:
                if endpoint not in {'health', 'ready'}:
                    hits.append(start)
                # Bound the stream, not merely the untrusted Content-Length.
                payload = bytearray()
                async with asyncio.timeout(10):
                    async for chunk in request.stream():
                        payload.extend(chunk)
                        if len(payload) > 2048:
                            break
                if len(payload) > 2048:
                    response = JSONResponse({'error': {'code': 'PAYLOAD_TOO_LARGE'}}, 413)
                else:
                    request.state.payload = bytes(payload)
                    response = await call_next(request)
        except TimeoutError:
            response = JSONResponse({'error': {'code': 'REQUEST_TIMEOUT'}}, 408)
        except Exception:
            response = JSONResponse({'error': {'code': 'INTERNAL_ERROR'}}, 500)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Request-ID'] = request_id
        LOG.info(json.dumps({'request_id': request_id, 'endpoint': endpoint,
                            'status': response.status_code, 'duration_ms': round((time.monotonic()-start)*1000, 2)}))
        return response

    def body(request):
        if request.headers.get('content-type', '').split(';')[0] != 'application/json':
            raise ValueError('INVALID_PAYLOAD')
        return json.loads(request.state.payload, parse_constant=lambda _: None)

    @app.get('/health')
    def health():
        return {'status': 'ALIVE'}

    @app.get('/ready')
    def ready():
        try:
            available = assess_location(0, 0, reader)['status'] != 'NO_ACTIVE_SNAPSHOT'
            return JSONResponse({'status': 'READY' if available else 'NOT_READY'}, 200 if available else 503)
        except Exception:
            return JSONResponse({'status': 'NOT_READY'}, 503)

    @app.post('/v1/risk/location')
    async def location(request: Request):
        try:
            value = body(request)
            if not isinstance(value, dict) or set(value) != {'latitude', 'longitude'}:
                raise ValueError('INVALID_PAYLOAD')
        except (ValueError, TypeError):
            return JSONResponse({'error': {'code': 'INVALID_PAYLOAD'}}, 400)
        try:
            result = await run_in_threadpool(assess_location, value['latitude'], value['longitude'], reader)
            return JSONResponse(project_mobile(result), HTTP_STATUS[result['status']])
        except Exception:
            return JSONResponse({'error': {'code': 'SERVICE_UNAVAILABLE'}}, 503)

    @app.post('/v1/feedback')
    async def submit_feedback(request: Request):
        try:
            value = validate_feedback(body(request))
        except (ValueError, TypeError):
            return JSONResponse({'error': {'code': 'INVALID_FEEDBACK'}}, 400)
        try:
            await run_in_threadpool(feedback.submit, value)
            return JSONResponse({'status': 'RECEIVED'}, 201)
        except Exception:
            return JSONResponse({'error': {'code': 'SERVICE_UNAVAILABLE'}}, 503)
    return app
