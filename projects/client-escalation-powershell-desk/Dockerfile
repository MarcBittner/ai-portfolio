FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates libicu72 && rm -rf /var/lib/apt/lists/*
RUN mkdir -p /opt/pwsh \
    && curl -fsSL https://github.com/PowerShell/PowerShell/releases/download/v7.4.6/powershell-7.4.6-linux-x64.tar.gz | tar xz -C /opt/pwsh \
    && chmod +x /opt/pwsh/pwsh
RUN useradd --create-home --uid 1001 app
WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7"
COPY src/ /app/src/
ENV PYTHONPATH=/app/src PORT=8080 PWSH=/opt/pwsh/pwsh POWERSHELL_TELEMETRY_OPTOUT=1 DOTNET_gcServer=0
USER app
EXPOSE 8080
CMD ["python", "-m", "escalation_desk"]
