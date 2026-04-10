# Dockerfile

FROM python:3.12-slim

# Install OS deps
RUN apt-get update && apt-get install -y build-essential && rm -rf /var/lib/apt/lists/*

# Set working dir
WORKDIR /app

# Copy dependencies and source
COPY requirements.txt ./
COPY vectorstore/ vectorstore

RUN pip install --upgrade pip && pip install -r requirements.txt

COPY . .

# Pass via: docker build --build-arg SERVER_VERSION=$(git rev-parse --short HEAD)
ARG SERVER_VERSION=unknown
ENV SERVER_VERSION=${SERVER_VERSION}


# Expose port
EXPOSE 8000

# Run the FastMCP server via streamable-http
CMD ["python", "main.py"]
