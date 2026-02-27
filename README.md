# 🍜 Thai Kitchen AI — PDF Assistant

A beautiful web-based AI assistant that reads the Thai Recipes PDF and answers your cooking questions.
Switch between **Groq (LLaMA3 - free)** and **OpenAI GPT-4o** live in the UI.

---

## 📁 Project Structure

```
pdf-assistant/
├── app.py                 ← Flask backend
├── templates/
│   └── index.html         ← Web UI
├── .env                   ← Your API keys (YOU CREATE THIS)
├── .env.example           ← Template
├── docker-compose.yml     ← PostgreSQL + pgvector
├── requirements.txt       ← Python dependencies
└── README.md
```

---

## 🚀 Setup (Do these IN ORDER)

### 1. Install Prerequisites
- [Python 3.10+](https://www.python.org/downloads/)
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) ← must be RUNNING
- [VS Code](https://code.visualstudio.com/)

### 2. Create `.env` file in project root
```
OPENAI_API_KEY=sk-your-actual-key
GROQ_API_KEY=gsk_your-actual-key
```
- OpenAI → https://platform.openai.com/api-keys
- Groq (free) → https://console.groq.com

### 3. Start the database
```bash
docker-compose up -d
```

### 4. Drop old table (only if you ran this before)
```bash
docker exec -it pgvector_db psql -U ai -d ai -c "DROP TABLE IF EXISTS ai.recipes;"
```

### 5. Install dependencies
```bash
pip install -r requirements.txt
```

### 6. Run the app
```bash
python app.py
```

### 7. Open browser
```
http://localhost:5000
```

First run loads the PDF (~30 sec), then you can start chatting!

---

## 💬 Example Questions
- What ingredients do I need for Pad Thai?
- How do I make Thai green curry?
- What can I substitute for fish sauce?
- Give me a simple Thai recipe for beginners

---

## 🛑 Stop
```bash
docker-compose down
```
