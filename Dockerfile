FROM node:24.12.0-bookworm-slim@sha256:7326fb2dbdce998edd72140946851be64ef4a643e8715e138ca467e8e9d92c99 AS ui
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json frontend/
RUN npm --prefix frontend ci
COPY frontend frontend
RUN npm --prefix frontend run build

FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
WORKDIR /app
ENV PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 PIP_DISABLE_PIP_VERSION_CHECK=1
COPY requirements-linux.txt .
RUN pip install --no-cache-dir -r requirements-linux.txt
RUN pip install --no-cache-dir tiktoken==0.12.0 pyarrow==23.0.1 'psycopg[binary]==3.3.9'
COPY requirements-research.txt .
RUN pip install --no-cache-dir -r requirements-research.txt
COPY ops/install_cli.py ops/
COPY docs/plans/reference-artifacts.lock.json docs/plans/paper-artifacts.lock.json docs/plans/
RUN python -m ops.install_cli
COPY harness harness
COPY configs configs
COPY ops ops
COPY adapters.json .
COPY web web
COPY evidence/safety-drill.json evidence/safety-drill.json
COPY --from=ui /src/web/workspace web/workspace
COPY skills skills
COPY examples examples
COPY integrations integrations
CMD ["python","-m","uvicorn","harness.service:app","--host","0.0.0.0","--port","8787","--no-access-log"]
