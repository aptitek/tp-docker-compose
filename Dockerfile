FROM python:3.12.8-alpine3.21 AS builder

WORKDIR /build
COPY api/app.py /build/app.py
RUN python3 -m py_compile /build/app.py

FROM python:3.12.8-alpine3.21 AS runtime

RUN addgroup -g 10001 -S appgroup \
    && adduser -u 10001 -S -G appgroup -H -s /sbin/nologin appuser \
    && mkdir -p /app /data \
    && chown -R 10001:10001 /app /data

WORKDIR /app
COPY --from=builder --chown=10001:10001 /build/app.py /app/app.py

USER 10001:10001
EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --retries=3 \
    CMD ["python3", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"]

ENTRYPOINT ["python3"]
CMD ["/app/app.py"]
