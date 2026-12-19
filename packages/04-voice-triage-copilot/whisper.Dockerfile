FROM ubuntu:24.04 AS build
RUN apt-get update && apt-get install -y --no-install-recommends cmake build-essential git ca-certificates curl && rm -rf /var/lib/apt/lists/*
WORKDIR /src
RUN git clone --depth 1 https://github.com/ggml-org/whisper.cpp.git . \
    && cmake -S . -B build -DCMAKE_BUILD_TYPE=Release \
    && cmake --build build --config Release -j 4 --target whisper-server \
    && bash models/download-ggml-model.sh tiny.en

FROM ubuntu:24.04
RUN apt-get update && apt-get upgrade -y && apt-get install -y --no-install-recommends libgomp1 libstdc++6 && rm -rf /var/lib/apt/lists/*
COPY --from=build /src/build/bin /usr/local/bin
COPY --from=build /src/models/ggml-tiny.en.bin /models/ggml-tiny.en.bin
ENV LD_LIBRARY_PATH=/usr/local/bin
USER 65532:65532
CMD ["whisper-server", "-m", "/models/ggml-tiny.en.bin", "--host", "0.0.0.0", "--port", "8080"]

