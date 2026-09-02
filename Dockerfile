FROM python:3.10-slim

# System dependencies install karein (LibreOffice + Poppler + Ghostscript)
RUN apt-get update && apt-get install -y \
    libreoffice \
    poppler-utils \
    ghostscript \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8080

CMD ["python", "bot.py"]
