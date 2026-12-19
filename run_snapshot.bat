@echo off
cd /d "C:\New folder\train-chatbot\backend"
"C:\New folder\train-chatbot\venv\Scripts\python.exe" snapshot.py >> "C:\New folder\train-chatbot\data\snapshot.log" 2>&1
