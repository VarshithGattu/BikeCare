# Official lightweight Python image
FROM python:3.12-alpine

# Prevent Python from writing .pyc files and buffer stdout/stderr for cleaner Docker logs
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Set working directory inside the container
WORKDIR /app

# Install dependencies first to leverage Docker layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the application source code into the container
COPY app/ ./app/
COPY run.py .

# Expose the Flask port
EXPOSE 5000

# Start the Flask application
CMD ["python", "run.py"]
