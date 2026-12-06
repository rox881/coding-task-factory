FROM python:3.11-slim

# Python चा वेग वाढवण्यासाठी आणि .pyc फाईल्स टाळण्यासाठी
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /workspace

# सर्वसामान्य Python प्रोजेक्ट्ससाठी लागणारी मुख्य टेस्टिंग टूल्स आधीच इन्स्टॉल करा
RUN pip install --no-cache-dir pytest pydantic fastapi httpx requests

CMD ["pytest"]