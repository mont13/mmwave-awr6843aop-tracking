FROM python:3.12-slim

# System libraries for matplotlib (TkAgg backend), serial access
RUN apt-get update && apt-get install -y --no-install-recommends \
        python3-tk \
        libgl1 \
        libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Python deps
RUN pip install --no-cache-dir pyserial matplotlib numpy

# Project files (vse co je v repu)
COPY cfg/ /app/cfg/
COPY firmware/ /app/firmware/
COPY *.py /app/
COPY *.md /app/

# Default: tracker visualizer
# Override pri docker run: docker run ... mmwave-tracker python mmwave_visualizer.py
ENV MPLBACKEND=TkAgg
CMD ["python", "tracker_visualizer.py"]
