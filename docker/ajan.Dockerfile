# Ajan servisi (Modül 3, ister 3.2/3.3). Kod: Ertuğrul (#50-52) · Dockerfile: Semanur (#54)
# Beklenen: ajan/main.py içinde `app` (FastAPI), bağımlılıklar ajan/requirements.txt
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /uygulama
COPY ajan/requirements.txt ./ajan/requirements.txt
RUN pip install --no-cache-dir -r ajan/requirements.txt
COPY ajan ./ajan
EXPOSE 8001
HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8001/health', timeout=2)"
CMD ["uvicorn", "ajan.main:app", "--host", "0.0.0.0", "--port", "8001"]
