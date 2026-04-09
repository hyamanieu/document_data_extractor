FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
CMD ["panel", "serve", "app/main.py", "--address", "0.0.0.0", "--port", "5006", "--allow-websocket-origin", "*", "--autoreload"]
