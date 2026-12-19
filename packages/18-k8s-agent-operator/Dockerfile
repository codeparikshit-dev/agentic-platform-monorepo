FROM golang:1.27.5-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY main.go ./
RUN CGO_ENABLED=0 GOOS=linux go build -trimpath -ldflags='-s -w' -o /controller main.go

FROM gcr.io/distroless/static-debian13:nonroot
COPY --from=build /controller /controller
ENTRYPOINT ["/controller"]
