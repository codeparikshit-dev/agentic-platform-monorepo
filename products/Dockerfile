FROM python:3.13-slim-trixie
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --create-home studio \
    && rm -rf /usr/local/lib/python3.13/site-packages/pip \
       /usr/local/lib/python3.13/site-packages/setuptools \
       /usr/local/lib/python3.13/site-packages/msgpack \
       /usr/local/lib/python3.13/site-packages/urllib3 /usr/local/bin/pip*
COPY . .
RUN PRODUCT_SECRET_KEY=build-only-not-used-at-runtime python manage.py collectstatic --noinput
USER 10001:10001
EXPOSE 8020
CMD ["gunicorn", "studio.wsgi:application", "--bind", "0.0.0.0:8020", "--workers", "2", "--threads", "2", "--timeout", "30", "--worker-tmp-dir", "/tmp", "--limit-request-line", "4094", "--limit-request-fields", "40", "--no-control-socket", "--forwarded-allow-ips", "*"]
