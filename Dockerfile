FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
COPY . /src
RUN pip install --no-cache-dir "/src[pdf]" && rm -rf /src
RUN useradd --create-home scanner
USER scanner
WORKDIR /media
ENTRYPOINT ["mediaguard"]
