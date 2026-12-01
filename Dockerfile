FROM python:3.12-slim
WORKDIR /app
RUN useradd --uid 10001 --create-home coinbot && mkdir /data && chown coinbot /data
COPY --chown=coinbot:coinbot coinbot/ /app/coinbot/
ENV PYTHONUNBUFFERED=1 COINBOT_DB=/data/coinbot.sqlite3
USER coinbot
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/healthz' % os.getenv('PORT', '3000'), timeout=3)"
# Hosting platforms such as Railway pass the listening port in $PORT.
CMD ["sh", "-c", "exec python -m coinbot.service --host 0.0.0.0 --port \"${PORT:-3000}\""]
