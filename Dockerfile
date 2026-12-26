FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd -m sg && mkdir /data && chown sg /data
USER sg
ENV SG_DB=/data/surfaceguard.db
EXPOSE 8000
CMD ["uvicorn", "surfaceguard.api:app", "--host", "0.0.0.0", "--port", "8000"]
