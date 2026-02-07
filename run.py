"""
Production entry point. Usage:
  gunicorn -w 1 -b 0.0.0.0:5000 run:app
"""
from backend.app import create_app

app = create_app()
