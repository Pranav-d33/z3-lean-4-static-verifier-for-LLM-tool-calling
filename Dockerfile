FROM python:3.13-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl && \
    rm -rf /var/lib/apt/lists/*

# Install OPA 1.2.0 (for benchmark comparison)
RUN curl -sL -o /usr/local/bin/opa \
    https://github.com/open-policy-agent/opa/releases/download/v1.2.0/opa_linux_amd64_static && \
    chmod +x /usr/local/bin/opa

# Install Lean 4 via elan
RUN curl -sL https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh | sh -s -- -y
ENV PATH="/root/.elan/bin:${PATH}"

# Install VeriTool
WORKDIR /app
COPY . .
RUN pip install -e .

CMD ["make", "all"]
