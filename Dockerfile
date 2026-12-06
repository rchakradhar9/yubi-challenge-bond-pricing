# Zero third-party dependencies: only the Python standard library is used,
# so the build is fully reproducible. Base image tag is pinned.
FROM python:3.12.3-slim
ENV PYTHONPATH=/app/src PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY pyproject.toml README.md SUBMISSION.md ./
COPY src ./src
COPY tests ./tests
COPY data ./data
CMD ["python", "-m", "bondengine", "run", "--data", "data", "--out", "out"]
