# 🐞 AutoGen Bug Fixer

An interactive bug-fixing assistant powered by [AutoGen](https://github.com/microsoft/autogen) and [Gradio](https://gradio.app).

## ✨ Features

* Accepts GitHub issue descriptions or IDs
* Uses multiple agents (e.g., GitHub fetcher, RAG, code writer)
* Outputs proposed patch plan or code fix
* Fully interactive Gradio frontend

---

## 🚀 Getting Started

### 1. Clone and Setup Environment

```bash
git clone https://github.com/yourname/autogen-bug-fixer.git
cd autogen-bug-fixer
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Environment Variables

Create a `.env` file:

```env
OPENAI_API_KEY=sk-...
```

### 3. Launch the App

```bash
chroma run --path ./db_path

python app.py #or 
gradio app.py --demo-name=ui
```

Gradio will launch at `http://localhost:7860`

---

## 🌐 Project Structure

```
bug_fixer/
├── agents/                # AutoGen agents (user_proxy, rag_agent, etc.)
├── utils/                 # RAG + GitHub helpers
├── app.py                 # Gradio UI
├── orchestrator.py        # GroupChat logic
├── requirements.txt       # Python deps
└── .env                   # Your keys (excluded from version control)
```

---

## ⚡ TODO (Next Steps)

* Add streaming output
* Add planner, reviewer, gitops agent
* Handle multi-turn conversations

---

## 🚫 Disclaimer

This is an experimental tool. Use caution when applying automatic code changes to production systems.

---

Made with ❤️ and [AutoGen](https://github.com/microsoft/autogen).
