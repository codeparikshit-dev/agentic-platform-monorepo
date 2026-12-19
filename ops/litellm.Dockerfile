FROM ghcr.io/berriai/litellm@sha256:bbd6a42197374609fba9da8ca2e4a48d96cae2c60662d94ecd4627fe3481bec3
USER 0
RUN apk add --no-cache glibc-2.44=2.44-r38 glibc-2.44-locale-posix=2.44-r38 libcrypt1-2.44=2.44-r38 ld-linux-2.44=2.44-r38
USER 65532:65532
