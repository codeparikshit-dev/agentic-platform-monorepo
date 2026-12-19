FROM python:3.13-slim
RUN pip install --no-cache-dir pytest==9.2.0 \
    && rm -rf /usr/local/lib/python3.13/site-packages/pip \
       /usr/local/lib/python3.13/site-packages/pip-*.dist-info \
       /usr/local/lib/python3.13/site-packages/setuptools* \
       /usr/local/lib/python3.13/site-packages/msgpack* \
       /usr/local/lib/python3.13/site-packages/urllib3*
WORKDIR /repo
USER 65532:65532
ENTRYPOINT ["pytest", "-q", "-p", "no:cacheprovider"]
