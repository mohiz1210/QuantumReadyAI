FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir .
COPY examples/demo_repository ./examples/demo_repository
COPY examples/sample_crypto_project ./examples/sample_crypto_project
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 QR_MODE=hosted
USER 65534:65534
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "quantumready.api:app", "--host", "0.0.0.0", "--port", "8000", "--limit-concurrency", "16"]
