# Image v2 construisible depuis le dépôt Git seul. Les modèles ML lourds ne
# sont pas versionnés : sans volume de modèles, l'application utilise son
# moteur de règles de secours. La base RAG source reste incluse dans le code.
FROM python:3.11-slim

WORKDIR /srv/tpe-support-agent-v2

RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 --shell /usr/sbin/nologin agent

COPY requirements.txt .
# Le dépôt PyPI standard peut sélectionner des dépendances CUDA de plusieurs
# centaines de Mo, y compris pour une image ARM sans GPU. Installer d'abord
# le wheel CPU officiel et exact empêche ce téléchargement inutile ; le pin
# identique dans requirements.txt est ensuite déjà satisfait.
RUN pip install --no-cache-dir "torch==2.13.0" \
      --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt

# Le service Qdrant persiste son propre volume et l'application reconstruit
# l'index depuis agent/ml/kb_documents.py au premier démarrage.
COPY --chown=agent:agent agent ./agent
RUN install -d -o agent -g agent ./models

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

USER agent

EXPOSE 9100

HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9100/health/live', timeout=3)" || exit 1

CMD ["python", "-m", "uvicorn", "agent.main:app", "--host", "0.0.0.0", "--port", "9100"]
