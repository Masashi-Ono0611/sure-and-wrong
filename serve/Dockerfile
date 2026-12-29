# syntax=docker/dockerfile:1@sha256:572cebbc2b15e6f84c077742952674889cb63cd5e9b80abdffcbe587b6f19183
# Telegraph's own scoring server (adapterexec) with our adapter. Build from the adapters/ folder:
#   docker build -f serve/Dockerfile -t sure-and-wrong .      (add --platform linux/amd64 and use the tag sure-and-wrong:amd64 for an Intel host)
# serve/go.mod and serve/go.sum replace the kit's files: go-ethereum 1.16.9 and x/crypto 0.62.0 fix known High findings.
FROM golang:1.26-bookworm@sha256:d82c8c8dab5c865232fec0667bc1d1e7796800739ec1cac0c9ba88dd744adeb0 AS build
ADD https://github.com/telegraphprotocol/telegraph-wasm-baseline.git#5a91ed1fcb0937a257f9f0107ea617a7f2ad221a /src
WORKDIR /src
COPY serve/go.mod serve/go.sum ./
ENV GOTOOLCHAIN=local GOFLAGS=-mod=readonly
RUN go mod download && go mod verify
RUN --network=none go test ./cmd/adapterexec && go build -trimpath -ldflags="-s -w" -o /adapterexec ./cmd/adapterexec

FROM scratch AS model
ARG R=https://github.com/telegraphprotocol/telegraph-foundation/releases/download/minicheck-deberta-v3-large-512-with-ref-v1-with-training-base
ADD --checksum=sha256:ec915083f2861de46875bfafee1a9c93070d81d71a91cb22689a4adb4705b726 --chmod=444 $R/foundation.json /m/
ADD --checksum=sha256:d59b85650bd3a31f4b29e6c23693336bd5a30674dc6431ea86905b9274b4f46f --chmod=444 $R/foundation.onnx /m/
ADD --checksum=sha256:fe6cc0ab8bd5edf2c83537f8578131bddb83376af55c04e84c50ca82c6ad761f --chmod=444 $R/foundation.onnx.data /m/
ADD --checksum=sha256:95436331aebd81ba5db9c21aa77fdf338cafbe270d574dd1299ab98a82f369bf --chmod=444 $R/foundation_engine.wasm /m/
ADD --checksum=sha256:23ce7d5588acea643b4bb7f2f2aae0dd5821b1f219ceb4807793d931728c9aff --chmod=444 $R/head.safetensors /m/
ADD --checksum=sha256:87b819198186452127a62d15ccbbe2aa1b46a3e08d6b3a8bcdde236ed6f726dc --chmod=444 $R/THIRD_PARTY_NOTICES.md /m/

# No shell, no Python, not root. Debian 13 still has a High finding in glibc with no fix (CVE-2026-146838); this base has none.
FROM cgr.dev/chainguard/glibc-dynamic@sha256:8d154854285799e1f29d173513103a977f92d5445dd67477cda6d81c63f6042d
USER 65532
COPY --from=model /m /m
COPY --from=build /src/LICENSE /LICENSE.telegraph-kit
COPY --from=build /adapterexec /adapterexec
COPY LICENSE /LICENSE
COPY --chmod=444 release/CONTENT_EXTRACTION.safetensors /CONTENT_EXTRACTION.safetensors
ENV FOUNDATION_MODEL_PATH=/m/foundation.json \
    FOUNDATION_MODEL_HASH=ec915083f2861de46875bfafee1a9c93070d81d71a91cb22689a4adb4705b726 \
    FOUNDATION_MODEL_VERSION=minicheck-deberta-v3-large \
    FOUNDATION_ENGINE_WASM_PATH=/m/foundation_engine.wasm \
    FOUNDATION_ENGINE_WASM_HASH=95436331aebd81ba5db9c21aa77fdf338cafbe270d574dd1299ab98a82f369bf
EXPOSE 8080
ENTRYPOINT ["/adapterexec", "--package", "/CONTENT_EXTRACTION.safetensors", "--listen", "0.0.0.0:8080"]
