FROM golang:1.27.5-bookworm AS compiler
WORKDIR /src
RUN git clone --depth 1 --branch v0.40.16 https://github.com/ollama/ollama.git . && test "$(git rev-parse HEAD)" = d63b702609c4300a2ca07be2bdb0adb9834725e5
RUN --mount=type=cache,target=/go/pkg/mod --mount=type=cache,target=/root/.cache/go-build \
    go get golang.org/x/net@v0.64.0 && go mod verify && \
    CGO_ENABLED=1 go build -p 3 -trimpath -buildmode=pie -ldflags="-s -w -X github.com/ollama/ollama/version.Version=0.40.16" -o /bin/ollama .
FROM ollama/ollama@sha256:910d0d8107b538fb0894e63163eb195de0cc7aefcbc666dc62d3b18f71124592
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get upgrade -y && rm -rf /var/lib/apt/lists/*
COPY --from=compiler /bin/ollama /usr/bin/ollama
