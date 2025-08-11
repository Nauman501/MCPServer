FROM python:3.11-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
COPY requirements.txt* requirments.txt* ./
RUN if [ -f requirements.txt ]; then pip install -r requirements.txt; \
    elif [ -f requirments.txt ]; then pip install -r requirments.txt; fi
COPY . .
EXPOSE 8002
CMD ["python", "app.py"]
