# Builder: the toolchain CI uses (dtolnay/rust-toolchain@stable, 1.100.1 on 2026-12-13),
# on bookworm to match the runtime image's glibc. Pinned by digest; bump tag and digest together.
FROM docker.io/library/rust:1.100.1-bookworm@sha256:e8e9a26557403bec5a37ba8b0c3f57ec0992f984ade7dee820071ab418a86b85 AS builder

WORKDIR /app

# Copy the whole workspace: Cargo.toml lists worker, client and shared as members,
# and cargo loads every member's manifest even to build one binary.
COPY Cargo.toml Cargo.lock ./
COPY shared ./shared
COPY client ./client
COPY worker ./worker

# Build release binary
RUN cargo build --release --locked --bin monkey-troop-worker

# Runtime image
FROM docker.io/library/debian:bookworm-slim@sha256:e67eeead736ff7bbe258ef088bff683635c561b1fcfefad0806c1df4ab49ce0e

RUN apt-get update && apt-get install -y \
    ca-certificates \
    python3 \
    python3-pip \
    && rm -rf /var/lib/apt/lists/*

# Install PyTorch (CPU) for benchmarking. The worker runs benchmark.py with python3 from a
# trusted system path (shared::get_secure_binary_path), so torch goes into the system
# interpreter; bookworm's PEP 668 guard needs the explicit flag for that. PyPI stays the
# primary index so torch's dependencies resolve from it (bookworm's pip 23.0 rejects some
# mirrored wheel metadata on the PyTorch index); `+cpu` sorts above the PyPI build.
RUN pip3 install --no-cache-dir --break-system-packages torch \
    --extra-index-url https://download.pytorch.org/whl/cpu

WORKDIR /app

# Copy binary and benchmark script; the worker runs `python3 benchmark.py` from /app.
COPY --from=builder /app/target/release/monkey-troop-worker /usr/local/bin/
COPY worker/benchmark.py /app/

CMD ["monkey-troop-worker"]
