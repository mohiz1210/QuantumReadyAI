FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir '.[semantic]' \
    && install -d -o 65534 -g 65534 /opt/quantumready/embeddings
COPY examples/demo_repository ./examples/demo_repository
COPY examples/sample_crypto_project ./examples/sample_crypto_project
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 QR_MODE=hosted \
    QR_HOSTED_SEMANTIC=1 QR_EMBEDDING_CACHE=/opt/quantumready/embeddings \
    HF_HOME=/opt/quantumready/embeddings/hub-cache HF_HUB_DISABLE_IMPLICIT_TOKEN=1
USER 65534:65534
RUN python -m quantumready prepare-embeddings
ENV HF_HUB_OFFLINE=1
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "quantumready.api:app", "--host", "0.0.0.0", "--port", "8000", "--limit-concurrency", "16"]
