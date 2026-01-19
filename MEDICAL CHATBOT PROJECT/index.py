from flask import Flask
import sys
import os

# Add the current directory and subdirectories to sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'medical'))
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'medical', 'MedicareAI'))

# Import the app
from medical.MedicareAI.app import app

# Vercel expects the application to be named 'app'
if __name__ == '__main__':
    app.run()
