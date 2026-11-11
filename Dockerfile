# 1. Build Vue
FROM node:20-alpine AS frontend-builder
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

# 2. Python backend
FROM python:3.12-slim
WORKDIR /code

# Nainstaluj systémové závislosti (včetně ssh)
RUN apt-get update && apt-get install -y \
    openssh-client \
    && rm -rf /var/lib/apt/lists/*

COPY ./requirements.txt /code/requirements.txt
RUN pip install --no-cache-dir --upgrade -r /code/requirements.txt

COPY ./app /code/app

# Zkopírujeme zabuilděné Vue
COPY --from=frontend-builder /frontend/dist /code/app/static

# Zkopírujeme SSH klíč (pro přístup na PC)
COPY ./.ssh /root/.ssh
RUN chmod 700 /root/.ssh && chmod 600 /root/.ssh/*

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8090"]