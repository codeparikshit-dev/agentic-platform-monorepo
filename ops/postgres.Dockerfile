FROM postgres:16@sha256:46c592b0bb6e4fe0b4278f2263ce1fe1e82354d143ffb55469e17a07a0fe0a2f AS upstream
FROM debian:trixie-slim AS build
RUN apt-get update && apt-get install -y --no-install-recommends build-essential curl ca-certificates bison flex libssl-dev libreadline-dev zlib1g-dev libicu-dev liblz4-dev libzstd-dev bzip2
WORKDIR /src
RUN curl -fsSLO https://ftp.postgresql.org/pub/source/v16.16/postgresql-16.16.tar.bz2 && \
    echo '9d5cd8633043b75740d5d59749c6b7365e6aeb53c47098b1a5e80bb18f87881a  postgresql-16.16.tar.bz2' | sha256sum -c - && \
    tar -xjf postgresql-16.16.tar.bz2 --strip-components=1
RUN apt-get install -y --no-install-recommends pkg-config
RUN sed -i '/^#define DEFAULT_PGSOCKET_DIR/s|"/tmp"|"/var/run/postgresql"|' src/include/pg_config_manual.h && \
    grep -q '/var/run/postgresql' src/include/pg_config_manual.h && \
    ./configure --prefix=/opt/pg --with-openssl --with-icu --with-lz4 --with-zstd \
    --without-libxml --without-libxslt \
    CFLAGS="-O2 -fstack-protector-strong -D_FORTIFY_SOURCE=2" LDFLAGS="-Wl,-z,relro,-z,now" && \
    make -j3 && make install && make -C contrib -j3 install
FROM debian:trixie-slim
RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends \
    locales libicu76 libssl3t64 libreadline8t64 zlib1g liblz4-1 libzstd1 ca-certificates && \
    rm -rf /var/lib/apt/lists/* && localedef -i en_US -f UTF-8 en_US.UTF-8 && \
    groupadd -r -g 999 postgres && useradd -r -u 999 -g postgres -d /var/lib/postgresql postgres && \
    install -d -o postgres -g postgres /var/lib/postgresql/data /var/run/postgresql /docker-entrypoint-initdb.d
COPY --from=build /opt/pg /opt/pg
COPY --from=upstream /usr/local/bin/docker-entrypoint.sh /usr/local/bin/
RUN echo "listen_addresses = '*'" >> /opt/pg/share/postgresql/postgresql.conf.sample
ENV PATH=/opt/pg/bin:$PATH LANG=en_US.utf8 PG_MAJOR=16 PGDATA=/var/lib/postgresql/data
USER postgres
STOPSIGNAL SIGINT
ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["postgres"]
