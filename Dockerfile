FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY backend backend
RUN useradd app && mkdir data && chown app data
USER app
CMD ["uvicorn","backend.app.main:app","--host","0.0.0.0","--port","8000"]
