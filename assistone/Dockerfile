FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ASSISTONE_ENV=staging

WORKDIR /app

RUN useradd --create-home --shell /usr/sbin/nologin assistone

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY alembic.ini /app/alembic.ini
COPY app /app/app
COPY migrations /app/migrations

RUN chown -R assistone:assistone /app
USER assistone

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
