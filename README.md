python -m venv venv 
venv\Scripts\activate 

pip install -r requirements.txt


▶️ Run Backend 
uvicorn backend.main:app --reload 
Backend runs at: http://127.0.0.1:8000 

🌐 Run Frontend 
Just open: frontend/index.html 
Or use Live Server in VS Code. # sst