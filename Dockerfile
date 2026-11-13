FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home workbench
COPY --chown=workbench:workbench app ./app
COPY --chown=workbench:workbench samples ./samples
RUN mkdir /app/data && chown workbench:workbench /app/data
USER workbench
EXPOSE 8765
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8765"]
