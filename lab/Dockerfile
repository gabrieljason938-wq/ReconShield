FROM python:3.11-slim

WORKDIR /app

RUN pip install --no-cache-dir cryptography==50.0.2

COPY lab/servers/ /app/servers/

EXPOSE 8081 8082 8443 8444 2121 2222 2525

CMD ["python", "servers/misconfigured_http.py"]
