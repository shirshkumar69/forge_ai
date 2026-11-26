FROM python:3.13.5-slim
RUN apt-get update && apt-get install -y --no-install-recommends git less ca-certificates && rm -rf /var/lib/apt/lists/*
RUN git clone https://github.com/pallets/click.git /app && git -C /app checkout --detach 08b803cf32ceb2ae6a772c62d5da42757a897d44
WORKDIR /app
RUN python -m pip install --no-cache-dir pytest==9.0.2 flit_core==3.12.0 && python -m pip install --no-build-isolation --no-deps -e .
