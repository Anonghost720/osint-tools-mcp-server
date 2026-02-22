FROM python:3.11-slim

# Install system dependencies
RUN apt-get update && apt-get install -y \
    git \
    wget \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Install Python OSINT tools
RUN pip install --no-cache-dir \
    sherlock-project \
    holehe \
    maigret \
    theharvester

# Clone and install SpiderFoot
RUN git clone https://github.com/smicallef/spiderfoot.git /opt/spiderfoot && \
    cd /opt/spiderfoot && \
    pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir --upgrade pyOpenSSL

# Clone and install GHunt
RUN pip install --no-cache-dir ghunt || true

# Clone and install Blackbird
RUN git clone https://github.com/p1ngul1n0/blackbird.git /opt/blackbird && \
    cd /opt/blackbird && \
    pip install --no-cache-dir -r requirements.txt || true

# Pre-download Blackbird WhatsMyName data file
RUN curl -fsSL -o /opt/blackbird/data/wmn-data.json \
    "https://raw.githubusercontent.com/WebBreacher/WhatsMyName/main/wmn-data.json" || true

# Copy server files
RUN mkdir -p /app/src
COPY src/osint_tools_mcp_server.py /app/src/
COPY src/osint_tools_mcp_server_sse.py /app/src/
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV MCP_HOST=0.0.0.0
ENV MCP_PORT=8085

# Expose port for SSE transport
EXPOSE 8085

# Default: run SSE server with API key auth
# Override with CMD ["python", "src/osint_tools_mcp_server.py"] for stdio mode
CMD ["python", "src/osint_tools_mcp_server_sse.py"]