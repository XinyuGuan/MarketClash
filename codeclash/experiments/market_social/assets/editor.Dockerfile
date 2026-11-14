FROM python:3.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
RUN pip install --no-cache-dir numpy==2.1.3
WORKDIR /workspace
# No simulator, historical submissions, test seeds, or repository history in any layer.
CMD ["sleep", "infinity"]
