FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOST=0.0.0.0 PORT=8040
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY leadrescue ./leadrescue
COPY web ./web
COPY server.py .
RUN mkdir -p /app/data && useradd -u 10001 -m appuser && chown -R appuser:appuser /app
USER appuser
EXPOSE 8040
CMD ["python","server.py"]
