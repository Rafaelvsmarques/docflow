FROM python:3.12-slim
RUN apt-get update && apt-get install --no-install-recommends -y poppler-utils tesseract-ocr tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 docflow \
    && mkdir /data && chown docflow:docflow /data
WORKDIR /app
COPY docflow /app/docflow
COPY examples /app/examples
USER docflow
EXPOSE 8765
CMD ["python", "-m", "docflow.server", "--container-bind", "--db", "/data/docflow.sqlite3"]
