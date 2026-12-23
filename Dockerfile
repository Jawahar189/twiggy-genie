FROM python:3.12-slim
WORKDIR /app
ENV HOST=0.0.0.0 PORT=3000 DB_PATH=/storage/twiggy.db PYTHONDONTWRITEBYTECODE=1
COPY backend/requirements.txt backend/
RUN pip install --no-cache-dir -r backend/requirements.txt && useradd -m twiggy && mkdir /storage && chown twiggy /storage
COPY backend/app backend/app
COPY data data
COPY frontend/src frontend/src
USER twiggy
EXPOSE 3000
CMD ["python","-m","backend.app.main"]
