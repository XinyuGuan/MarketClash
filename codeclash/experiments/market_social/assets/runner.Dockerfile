FROM python:3.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=/engine
RUN pip install --no-cache-dir numpy==2.1.3
COPY codeclash/arenas/marketclash/runtime/ /engine/
COPY codeclash/experiments/market_social/assets/validate_policy.py /engine/validate_policy.py
WORKDIR /engine
