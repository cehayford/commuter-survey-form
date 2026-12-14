FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN DJANGO_SECRET_KEY=build-only python manage.py collectstatic --noinput
EXPOSE 8000
ENTRYPOINT ["sh", "-c", "python manage.py migrate --noinput && python manage.py ensure_admin && exec \"$@\"", "--"]
CMD ["gunicorn", "ridesurvey.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3"]
