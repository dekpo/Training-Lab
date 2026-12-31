FROM debian:trixie-slim
RUN apt-get update && apt-get install -y --no-install-recommends bash bats shellcheck git jq ca-certificates && rm -rf /var/lib/apt/lists/*
RUN git config --system user.name dev && git config --system user.email dev@example.invalid && git config --system init.defaultBranch main
