FROM python:3.12-slim
WORKDIR /app
COPY data-pipeline/requirements-alpha.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --create-home runtime
COPY data-pipeline/src/location_query /app/location_query
COPY data-pipeline/src/risk_http/__init__.py data-pipeline/src/risk_http/application.py data-pipeline/src/risk_http/mobile_projection.py /app/risk_http/
COPY data-pipeline/src/alpha_api /app/alpha_api
USER 10001
ENV PORT=8080 PYTHONUNBUFFERED=1
CMD ["sh", "-c", "exec uvicorn alpha_api.app:create_app --factory --host 0.0.0.0 --port ${PORT} --workers 1 --no-access-log --no-proxy-headers --timeout-keep-alive 5 --timeout-graceful-shutdown 8"]
