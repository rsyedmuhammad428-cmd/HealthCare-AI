# 🏥 HealthCare AI Agent

**HealthCare AI Agent** is an AI-powered healthcare assistant designed to help users understand health-related questions, analyze medical reports, and access useful healthcare information through an intelligent conversational interface.

Built using **Python, FastAPI, LangChain, and LangGraph**, the application combines LLM-powered responses, specialized AI nodes, document processing, OCR, machine learning components, and a SQLite database.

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
    B --> C[Intent Detection]
    C --> D{LangGraph Router}

    D --> E[Triage Node]
    D --> F[Researcher Node]
    D --> G[Lifestyle Node]
    D --> H[General Node]

    E --> I[LLM Processing]
    F --> I
    G --> I
    H --> I

    I --> J[Generate Response]
    J --> K[Return to User]
```

### Specialized AI Nodes

| AI Node | Responsibility |
|---|---|
| Triage Node | Handles symptom-related queries and potentially urgent health concerns. |
| Researcher Node | Uses external research tools to gather relevant healthcare information. |
| Lifestyle Node | Handles general wellness, nutrition, and lifestyle-related questions. |
| General Node | Processes general healthcare conversations that do not require specialized routing. |

### LangGraph State Management

The workflow uses a shared state structure to maintain information throughout execution.

The state includes:

- `messages` – Conversation messages.
- `intent` – Detected query category.
- `response` – Generated assistant response.

This allows nodes to process the same conversation context and return their results through the graph.

### Intent Detection and Machine Learning

The project contains two intent-detection components:

1. **Rule-Based Intent Detection:** Used by the active LangGraph workflow to identify query categories and route requests.
2. **TF-IDF + Logistic Regression:** A separate machine learning classifier available in the `nlu/` directory for text classification.

The standalone ML classifier is not currently connected to the active LangGraph workflow.

## 🤖 LLM Integration

The application supports multiple LLM providers to offer flexibility in model selection.

| Provider | Model |
|---|---|
| Groq | `openai/gpt-oss-20b` |
| Google Gemini | `gemini-2.0-flash-lite` |
| OpenRouter | `mistralai/mistral-7b-instruct:free` |

The provider configuration and client initialization are managed in:

```text
healthcare/models.py
```

The application uses a configured provider-selection order. Provider initialization fallback should not be confused with guaranteed automatic recovery from every generation-time API failure.

## 🔎 Medical Research Tools

The project includes research and utility tools in `healthcare/tools.py`.

Main capabilities include:

- DuckDuckGo-based web searching.
- Bing search fallback.
- Wikipedia information retrieval.
- Fetching content from permitted medical websites.
- Saving and loading files.
- Displaying retrieved research information.

These tools help the Researcher Node access additional information when processing relevant queries.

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
| Machine Learning | Scikit-learn, TF-IDF, Logistic Regression |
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
│   ├── graph.py                 # LangGraph workflow and state management
│   ├── nodes.py                 # Specialized healthcare AI nodes
│   ├── models.py                # LLM provider configuration
│   ├── tools.py                 # Web research and utility tools
│   └── report_parser.py         # Medical document extraction
│
├── nlu/
│   ├── classifier.py            # TF-IDF and Logistic Regression classifier
│   └── train.py                 # Machine learning model training
│
├── website/
│   ├── app.py                   # Website API routes
│   ├── auth.py                  # Authentication and JWT handling
│   └── database.py              # SQLite database operations
│
├── templates/
│   ├── index.html               # Main application interface
│   └── upload_modal.html        # Medical report upload interface
│
├── static/
│   ├── style.css                # Frontend styling
│   ├── script.js                # Main frontend interactions
│   └── upload.js                # Upload-related functionality
│
├── uploads/                     # Runtime uploaded documents
├── artifacts/                   # Runtime and generated data
│
├── app.py                       # Application entry point
├── main.py                      # Local Uvicorn entry point
├── requirements.txt             # Python dependencies
├── Dockerfile                   # Docker image configuration
├── docker-compose.yml           # Docker Compose configuration
├── render.yaml                  # Render deployment configuration
├── .env.example                 # Environment variables template
├── .dockerignore                # Docker ignored files
│
├── DEPLOYMENT_A_TO_Z.md         # Deployment instructions
├── UPLOAD_FEATURE_SETUP.md      # Upload feature documentation
└── README.md                    # Project documentation
```

*Note: Runtime directories and generated database files may be created when the application runs and may not be included in the Git repository.*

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
GOOGLE_API_KEY=your_google_api_key
OPENROUTER_API_KEY=your_openrouter_api_key

HOST=0.0.0.0
PORT=8000
```

Keep your API keys private and never commit your `.env` file to GitHub.

### 5. Run the Application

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
- Integrating the ML intent classifier into the LangGraph workflow.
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
