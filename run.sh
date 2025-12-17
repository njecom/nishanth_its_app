#!/bin/bash
set -e

echo "🔹 Checking Python..."
python3 --version

echo "🔹 Creating virtual environment..."
python3 -m venv venv

echo "🔹 Activating virtual environment..."
source venv/bin/activate

echo "🔹 Upgrading pip..."
pip install --upgrade pip

echo "🔹 Installing requirements..."
pip install -r requirements.txt

echo "🔹 Setting Flask environment variables..."
export FLASK_APP=app.py
export FLASK_ENV=development

echo "🚀 Starting Flask server on http://127.0.0.1:7000"
flask run --host=127.0.0.1 --port=7000

