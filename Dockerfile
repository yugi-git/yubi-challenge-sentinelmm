FROM python:3.13.5-slim-bookworm
ENV PYTHONPATH=/app/src PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY src ./src
COPY tests ./tests
COPY config ./config
RUN python -m unittest discover -s tests -v
CMD ["python", "-m", "sentinelmm", "run", "--live"]
