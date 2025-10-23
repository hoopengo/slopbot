FROM python:3.13-slim

WORKDIR /app

RUN apt-get update && apt-get install ffmpeg libsm6 libxext6  -y

# Copy requirements
COPY pyproject.toml ./
COPY uv.lock ./

# Install uv and dependencies
RUN pip install uv
RUN uv sync --frozen

# Copy source code
COPY src/ ./src/
COPY .env.example ./

# Create data directory
RUN mkdir -p data

# Create non-root user
RUN useradd --create-home --shell /bin/bash app
RUN chown -R app:app /app
USER app

# Expose port for health checks (if needed)
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD uv run python -c "import asyncio; import sys; sys.path.append('/app/src'); from main import health_check; asyncio.run(health_check())" || exit 1

# Run the application
CMD ["uv", "run", "python", "-m", "src.main"]