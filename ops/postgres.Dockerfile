FROM postgres:16@sha256:46c592b0bb6e4fe0b4278f2263ce1fe1e82354d143ffb55469e17a07a0fe0a2f
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/* && rm /usr/local/bin/gosu
USER postgres
