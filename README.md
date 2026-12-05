---
title: Healthcare AI Agent
emoji: 🏥
colorFrom: green
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

# 🏥 HealthCare AI Agent

**HealthCare AI Agent** is an AI-powered healthcare assistant designed to help users understand health-related questions, analyze medical reports, and access useful healthcare information through an intelligent conversational interface.

Built using **Python, FastAPI, LangChain, and LangGraph**, the application combines LLM-powered responses, specialized AI nodes, retrieval-augmented generation (RAG), document processing, OCR, and a SQLite database.

**Powered by RazaZaidi.AI**

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11-blue?logo=python" />
  <img src="https://img.shields.io/badge/FastAPI-Backend-green?logo=fastapi" />
  <img src="https://img.shields.io/badge/LangChain-AI-orange" />
  <img src="https://img.shields.io/badge/LangGraph-Agentic%20AI-purple" />
  <img src="https://img.shields.io/badge/Database-SQLite-blue?logo=sqlite" />
  <img src="https://img.shields.io/badge/Docker-Supported-blue?logo=docker" />
</p>

## 🌐 Live Demo

**Try the application:** [HealthCare AI Agent – Hugging Face Spaces](https://huggingface.co/spaces/RazaZaidi/healthcare-ai-agent)

## ✨ Key Features

- **AI Healthcare Chat:** Interactive assistant for general health-related questions and information.
- **Multi-Agent Architecture:** Uses LangGraph to route queries to specialized healthcare nodes.
- **Symptom Triage:** Identifies symptom-related queries and provides appropriate general guidance.
- **Medical Report Analysis:** Extracts and interprets information from uploaded medical documents.
- **OCR Integration:** Extracts text from medical images using Tesseract OCR.
- **Web-Based Medical Research:** Retrieves supporting information from sources such as WHO, CDC, NIH, PubMed, and other permitted websites.
- **Multiple LLM Providers:** Supports Groq, Google Gemini, and OpenRouter.
- **User Authentication:** Registration and login with password hashing and JWT authentication.
- **Chat History:** Stores and retrieves previous conversations.
- **Health Profile:** Allows users to maintain personal health information.
- **Voice Input:** Supports browser-based speech recognition.
- **SQLite Database:** Stores user accounts, conversations, medical reports, and health profiles.

## 🧠 AI Architecture

The application uses **LangChain and LangGraph** to organize the AI workflow. Instead of handling every query through one general-purpose function, it routes requests to specialized nodes based on detected intent.

### LangGraph Workflow

```mermaid
flowchart TD
    A[User Input] --> B[FastAPI Backend]
    B --> C[Triage: intent detection]
    C -->|emergency| E[Emergency Node<br/>vetted first-aid templates]
    C -->|report| R[Report Node<br/>uploaded report + lab checks]
    C -->|research| F[Researcher Node]
    C -->|lifestyle| G[Lifestyle Node]
    C -->|general| H[General Node]

    F & G & H --> S[Retrieval: curated facts + MedlinePlus + Wikipedia + web]
    S --> I[Grounded LLM generation]
    R --> I
    I --> V[Citation check + source list]
    E --> K[Return to User]
    V --> K
```

### Specialized AI Nodes

| AI Node | Responsibility |
|---|---|
| Triage | Detects the intent (emergency, report, research, lifestyle, general); follow-ups like "tell me more" keep the previous topic. |
| Emergency | Answers known emergencies (CPR, choking, heart attack, stroke, bleeding, burns, fractures, crisis support) from fixed, reviewed first-aid steps with local emergency numbers (1122 in Pakistan). |
| Report | Explains uploaded lab reports using only values found in the file, plus rule-based checks against standard adult ranges. |
| Researcher | In-depth explanations of diseases, treatments and healthcare technology, with citations. |
| Lifestyle | Diet, exercise, sleep and habit coaching with locally relevant (Pakistani/South Asian) examples. |
| General | Everyday health questions, medicines and small talk. |

### Anti-Hallucination Design

- **Curated reference facts** (`healthcare/knowledge.py`): verified thresholds and limits (AHA blood pressure, ADA diabetes, lipids, BMI incl. Asian cut-offs, vital signs, NHS paracetamol/ibuprofen doses, WHO activity, sleep) are retrieved first.
- **Live retrieval** (`healthcare/retrieval.py`): MedlinePlus (NIH), Wikipedia and DuckDuckGo in parallel; trusted medical publishers are ranked first and irrelevant results dropped.
- **Strict prompts** (`healthcare/prompts.py`): cite only retrieved sources, never invent numbers, doses or references, say when unsure, reply in the user's language (incl. Roman Urdu).
- **Citation verification** (`healthcare/nodes.py`): citations to non-existent sources are removed and the source list is built by the app, not the model.
- **Graceful degradation**: if every LLM fails, users still get the retrieved sources or a rule-based report summary.

## 🤖 LLM Integration

| Order | Provider | Default model (env var) |
|---|---|---|
| 1 | Groq | `openai/gpt-oss-120b` (`GROQ_MODEL`) |
| 2 | Groq | `openai/gpt-oss-20b` (`GROQ_BACKUP_MODEL`) |
| 3 | Google Gemini | `gemini-2.5-flash` (`GEMINI_MODEL`) |
| 4 | OpenRouter | `google/gemma-4-31b-it:free` (`OPENROUTER_MODEL`) |

Configured in `healthcare/models.py`. Only providers with an API key are used, and fallback happens automatically when a call fails (rate limit, timeout, retired model).

## 📄 Medical Report Processing

The report-processing module extracts useful information from uploaded medical documents and prepares it for analysis.

### Supported Processing Technologies

| Technology | Purpose |
|---|---|
| pdfplumber | Extracts text from PDF documents. |
| Tesseract OCR | Extracts text from medical images. |
| Pillow | Handles image processing. |
| ZIP/XML | Reads DOCX document content. |
| Regular Expressions | Identifies selected medical values and patterns. |

### Extracted Medical Information

The parser can identify values such as:

- Blood pressure
- Heart rate
- Blood glucose
- Hemoglobin
- Cholesterol
- Creatinine
- HbA1c

### Document Processing Workflow

```mermaid
flowchart TD
    A[Upload Medical Report] --> B[File Validation]
    B --> C[Document Parser]
    C --> D{File Type}
    D --> E[PDF Text Extraction]
    D --> F[Image OCR]
    D --> G[DOCX Extraction]
    D --> H[TXT Extraction]
    E --> I[Extracted Text]
    F --> I
    G --> I
    H --> I
    I --> J[Medical Value Extraction]
    J --> K[AI Report Analysis]
    K --> L[Result to User]
```

> **RAG clarification:** The current implementation uses document text extraction and LLM-based analysis. It does not yet implement a complete vector-based Retrieval-Augmented Generation (RAG) pipeline with document chunking, embeddings, semantic retrieval, and a vector database.

## 🗄️ Database Architecture

The application uses **SQLite** for persistent application data.

The database logic is maintained in `website/database.py`.

| Table | Purpose |
|---|---|
| Users | Stores registered user accounts and authentication information. |
| Chat History | Stores user conversations and assistant responses. |
| Medical Reports | Maintains uploaded report records and related information. |
| Health Profiles | Stores user-provided health profile information. |

SQLite provides lightweight, file-based storage without requiring a separate database server.

## 🔐 Authentication and Security

The application implements several basic security mechanisms:

- Password hashing using **bcrypt**.
- Token-based authentication using **JWT**.
- Token expiration.
- Protected endpoints for authenticated operations.
- File upload validation.
- Restricted web research sources.

**Security note:** Before production use, configure a strong secret key, review CORS settings, validate upload handling, and secure authentication tokens and medical data.

## 🖥️ Frontend

The frontend uses a lightweight web architecture:

- **HTML:** Application structure and interface.
- **CSS:** Styling and responsive layout.
- **JavaScript:** Chat interactions and frontend functionality.
- **Jinja2:** Server-side HTML templating.

The frontend communicates with the FastAPI backend through REST API endpoints.

## 🛠️ Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python |
| Backend Framework | FastAPI |
| ASGI Server | Uvicorn |
| AI Frameworks | LangChain, LangGraph |
| LLM Providers | Groq, Google Gemini, OpenRouter |
| Retrieval (RAG) | MedlinePlus (NIH), Wikipedia, DuckDuckGo, curated reference facts |
| Database | SQLite |
| Authentication | JWT, bcrypt |
| PDF Processing | pdfplumber |
| OCR | Tesseract |
| Image Processing | Pillow |
| Frontend | HTML, CSS, JavaScript |
| Templating | Jinja2 |
| Containerization | Docker, Docker Compose |
| Deployment | Hugging Face Spaces, Render |

## 📁 Project Structure

```text
HealthCare-AI/
│
├── healthcare/
│   ├── graph.py                 # LangGraph workflow and state
│   ├── nodes.py                 # Agent nodes, citation verification
│   ├── routing.py               # Intent detection
│   ├── prompts.py               # System prompts and accuracy rules
│   ├── retrieval.py             # MedlinePlus / Wikipedia / web retrieval
│   ├── knowledge.py             # Curated reference facts
│   ├── emergency.py             # Vetted first-aid templates
│   ├── models.py                # LLM providers and fallback chain
│   └── report_parser.py         # Report text extraction and lab checks
│
├── website/
│   ├── app.py                   # API routes
│   ├── auth.py                  # Authentication and JWT
│   ├── database.py              # SQLite operations
│   └── templates/index.html     # Main interface
│
├── static/                      # style.css, script.js, upload.js
├── tests/                       # pytest suite
│
├── app.py                       # Entry point (uvicorn app:app)
├── main.py                      # Local run script
├── requirements.txt             # Python dependencies
├── requirements-dev.txt         # Test dependencies
├── Dockerfile                   # Docker image (used by Hugging Face Spaces)
├── docker-compose.yml
├── render.yaml
└── .env.example                 # Environment variables template
```

*Runtime folders (`uploads/`, `artifacts/`) and the SQLite database are created when the app runs and are not committed.*

## ⚙️ Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/rsyedmuhammad428-cmd/HealthCare-AI.git

cd HealthCare-AI
```

### 2. Create a Virtual Environment

```bash
python -m venv venv
```

Activate the environment:

**Windows:**

```bash
venv\Scripts\activate
```

**Linux/macOS:**

```bash
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file in the project root using `.env.example` as a template.

Add your API keys and configuration:

```env
SECRET_KEY=your_secret_key

GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-120b
GOOGLE_API_KEY=your_google_api_key
OPENROUTER_API_KEY=your_openrouter_api_key

HOST=0.0.0.0
PORT=8000
```

Keep your API keys private and never commit your `.env` file to GitHub.

### 5. Run the Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

### 6. Run the Application

```bash
uvicorn main:app --reload
```

Open the application:

```text
http://localhost:8000
```

## 🔌 Main API Endpoints

The FastAPI backend provides endpoints for authentication, AI conversations, medical reports, and health profiles.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Loads the main application. |
| GET | `/api/health` | Checks application status. |
| POST | `/api/register` | Registers a new user. |
| POST | `/api/login` | Authenticates a user. |
| POST | `/api/chat` | Processes AI chat messages. |
| POST | `/api/chat-upload` | Processes chat requests with uploaded content. |
| GET | `/api/history` | Retrieves conversation history. |
| POST | `/api/clear` | Clears chat history. |
| POST | `/api/upload-report` | Uploads a medical report. |
| GET | `/api/reports` | Retrieves report records. |
| GET | `/api/report/{report_id}` | Retrieves a specific report. |
| DELETE | `/api/report/{report_id}` | Deletes a report. |
| POST | `/api/health-profile` | Creates or updates a health profile. |
| GET | `/api/health-profile` | Retrieves a health profile. |

## 🐳 Docker Deployment

The project includes Docker support for containerized deployment.

Build and start the application:

```bash
docker compose up --build
```

The Docker configuration uses Python 3.11, installs the required system dependencies including Tesseract, and exposes the application on port `7860`.

For cloud deployment, the repository also includes a Render configuration and deployment documentation.

## 🚀 Future Improvements

Potential improvements for future versions include:

- Implementing complete RAG using LangChain, embeddings, and a vector database.
- Improving medical document extraction and OCR accuracy.
- Adding more structured healthcare data visualization.
- Improving evaluation and safety controls for AI-generated responses.
- Adding more medical data sources and retrieval capabilities.

## ⚠️ Medical Disclaimer

HealthCare AI is an educational and informational project. It is not a substitute for professional medical advice, diagnosis, or treatment.

Always consult a qualified healthcare professional for medical concerns. Do not rely on AI-generated responses for emergency medical decisions.

## 👨‍💻 Author

**Syed Muhammad Raza Zaidi**

- GitHub: [@rsyedmuhammad428-cmd](https://github.com/rsyedmuhammad428-cmd)
- LinkedIn: [Syed Muhammad Raza Zaidi](https://www.linkedin.com/in/syed-muhammad-raza-zaidi-286957373/)
- Portfolio: [Raza AI Portfolio](https://raza-ai-portfolio.vercel.app/)

---

<p align="center">
  <b>Built with ❤️ by RazaZaidi.AI</b>
</p>
