FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOSTED=1 MODE=gemini PORT=8000 DATA_DIR=/data RUN_LOCATION=Hamravesh
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 tzdata ca-certificates && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ app/
COPY prompts/ prompts/
COPY evals/ evals/
COPY evidence/v7-offline/ evidence/v7-offline/
COPY container.py .
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.getenv('PORT','8000')+'/healthz',timeout=4)"
CMD ["python", "container.py"]
