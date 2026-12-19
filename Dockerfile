FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG PACKAGE
COPY packages/${PACKAGE}/*.py ./
USER 65532:65532
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8000"]
