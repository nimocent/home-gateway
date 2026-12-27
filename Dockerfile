FROM python:3.12-alpine
RUN apk add --no-cache curl ca-certificates \
 && curl -fsSL -o /tmp/mihomo.gz https://github.com/MetaCubeX/mihomo/releases/download/v1.19.36/mihomo-linux-amd64-compatible-v1.19.36.gz \
 && gzip -d /tmp/mihomo.gz && mv /tmp/mihomo /usr/local/bin/mihomo && chmod +x /usr/local/bin/mihomo
WORKDIR /app
COPY gen.py server.py start.sh ./
RUN chmod +x start.sh
EXPOSE 8080
CMD ["./start.sh"]
