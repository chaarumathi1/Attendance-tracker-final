FROM python:3.11-slim


RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential gcc libffi-dev libssl-dev \
  && rm -rf /var/lib/apt/lists/*


WORKDIR /app


COPY requirements.txt /app/


RUN pip install --no-cache-dir -r requirements.txt


COPY . /app


RUN useradd -m appuser
USER appuser


ENV PYTHONUNBUFFERED=1 \
    FLASK_APP=app.py \
    FLASK_ENV=production


EXPOSE 5000


CMD ["gunicorn", "app:app", "-b", "0.0.0.0:5000", "--workers", "2", "--access-logfile", "-", "--error-logfile", "-"]
