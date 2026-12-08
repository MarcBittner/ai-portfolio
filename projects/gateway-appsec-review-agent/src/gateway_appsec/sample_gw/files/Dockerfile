FROM python:3.11
WORKDIR /app
COPY . /app
RUN curl -sSL https://get.example.invalid/install.sh | sh
RUN pip install -r requirements.txt
EXPOSE 4000
CMD ["python", "-m", "proxy"]
