FROM node:22-slim@sha256:c88745c2d38bc82ba20d2bdfdb18423b1d2b8968dbcfc6dbae140044ed14b31e AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.11-slim@sha256:460ebf263e489b10d56154d7e3f4380623a3dbbb28c1c71d49a0a9766864801d AS python
WORKDIR /aplomb
RUN pip install --no-cache-dir uv==0.13.14
COPY pyproject.toml uv.lock README.md LICENSE ./
RUN uv sync --frozen --no-dev

FROM python:3.11-slim@sha256:460ebf263e489b10d56154d7e3f4380623a3dbbb28c1c71d49a0a9766864801d
WORKDIR /aplomb
# The process that reads PDFs has no right on the system, and the library has its own volume.
RUN useradd --uid 10001 --no-create-home aplomb && install -d -o aplomb /data
COPY --from=python /aplomb/.venv .venv
COPY --from=web /web/dist web/dist
COPY aplomb/ aplomb/
COPY LICENSE ./
ENV PATH=/aplomb/.venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 APLOMB_DATA=/data
USER aplomb
VOLUME /data
EXPOSE 8400
# 0.0.0.0 inside the container only: Compose publishes the port on 127.0.0.1.
CMD ["python", "-m", "aplomb", "--host", "0.0.0.0"]
