FROM python:3.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
RUN pip install --no-cache-dir numpy==2.1.3
COPY runtime/ /engine/
COPY evaluate_batch.py /engine/evaluate_batch.py
RUN chmod -R go-rwx /engine
WORKDIR /engine
CMD ["python", "evaluate_batch.py"]
