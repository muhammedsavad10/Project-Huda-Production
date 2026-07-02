# Use python 3.11 slim image
FROM python:3.11-slim

# Prevent python from writing pyc files and enable logging buffering
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Copy requirements file
COPY requirements.txt .

# Optimize PyTorch size by installing the CPU-only version first.
# This prevents downloading massive CUDA binaries (reducing download size from 1.5GB to ~150MB).
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

# Install the rest of the application requirements
RUN pip install --no-cache-dir -r requirements.txt

# Copy rest of the application
COPY . .

# Expose FastAPI server port
EXPOSE 8000

# Set startup run command
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
