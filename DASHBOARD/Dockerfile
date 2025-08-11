FROM python:3.11-slim

WORKDIR /app

RUN set -eux; \
    apt-get update -o Acquire::ForceIPv4=true -o Acquire::Retries=5; \
    apt-get install -y --no-install-recommends \
        libdmtx0a libdmtx-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["bash","-lc","streamlit run app.py --server.port=${PORT:-8000} --server.address=0.0.0.0"]

