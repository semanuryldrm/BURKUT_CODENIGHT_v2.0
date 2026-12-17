# Hava servisi (Modül 3, ister 3.5).  Sorumlu: Semanur (#53, #54)
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HAVA_JSON=/uygulama/data/hava.json
WORKDIR /uygulama
RUN pip install --no-cache-dir fastapi "uvicorn[standard]"
COPY hava_servisi ./hava_servisi
COPY data/hava.json ./data/hava.json
EXPOSE 8002
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8002/health', timeout=2)"
CMD ["uvicorn", "hava_servisi.main:app", "--host", "0.0.0.0", "--port", "8002"]
