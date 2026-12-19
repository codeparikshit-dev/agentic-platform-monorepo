FROM python:3.13-slim
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && pip uninstall -y msgpack setuptools urllib3
COPY auth_shared.py ./
ARG PACKAGE
COPY packages/${PACKAGE}/*.py ./
USER 65532:65532
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8000"]
