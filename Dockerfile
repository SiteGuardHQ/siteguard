FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py sites.json ./
RUN mkdir /data /accounts && chown 10001:10001 /data /accounts
USER 10001:10001
ENV SITEGUARD_DB=/data/siteguard.db PYTHONUNBUFFERED=1
CMD ["python","-m","uvicorn","api:app","--host","0.0.0.0","--port","8000"]
