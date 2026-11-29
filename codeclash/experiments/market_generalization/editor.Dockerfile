FROM python:3.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends git jq && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir numpy==2.1.3
WORKDIR /workspace
# This image intentionally contains neither the engine nor reference strategies.
CMD ["sleep", "infinity"]
