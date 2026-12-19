FROM qdrant/qdrant@sha256:82ffd84c4e2fff9634e7d2ef1e48c17f397585e0f96e6d90362b95c89d8e6439
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get upgrade -y && rm -rf /var/lib/apt/lists/*
RUN rm -rf /qdrant/static
