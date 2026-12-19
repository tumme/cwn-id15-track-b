FROM python:3.12-alpine
WORKDIR /srv
COPY server.py ./server.py
ENV PYTHONUNBUFFERED=1
EXPOSE 8001 8002
CMD ["python", "server.py"]
