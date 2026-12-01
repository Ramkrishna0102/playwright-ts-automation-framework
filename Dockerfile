# Run the whole suite in a clean container:
#   docker build -t api-tests .
#   docker run --rm -v ${PWD}/reports:/app/reports api-tests
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && python -m playwright install --with-deps chromium
COPY . .
CMD ["pytest", "-n", "auto", "-m", "not external"]
