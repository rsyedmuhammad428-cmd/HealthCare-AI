# HealthCare AI Agent

An AI-powered healthcare assistant built with **FastAPI, LangChain, and LangGraph**. It helps users understand health-related questions, analyze medical reports, extract health information, and access reliable medical resources.

**Powered by RazaZaidi.AI**

![Python](https://img.shields.io/badge/Python-3.11-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-green)
![LangChain](https://img.shields.io/badge/LangChain-AI-orange)
![LangGraph](https://img.shields.io/badge/LangGraph-Agentic_AI-purple)
![SQLite](https://img.shields.io/badge/Database-SQLite-blue)

## Live Demo

[Try HealthCare AI Agent](https://huggingface.co/spaces/RazaZaidi/healthcare-ai-agent)

## Features

- **AI Healthcare Assistant:** Answers general health-related questions.
- **Multi-Agent Workflow:** Uses LangGraph to route requests to specialized AI nodes.
- **Medical Report Analysis:** Extracts and explains information from uploaded reports.
- **OCR Support:** Extracts text from medical images using Tesseract.
- **Health Profile:** Stores user health information.
- **Chat History:** Saves previous conversations.
- **Web Research:** Retrieves information from sources such as WHO, CDC, NIH, and PubMed.
- **Multiple LLM Providers:** Supports Groq, Google Gemini, and OpenRouter.
- **Voice Input:** Supports browser-based speech recognition.
- **Authentication:** User registration and login with JWT authentication.

## AI Architecture

The project uses **LangChain and LangGraph** to organize healthcare conversations into a multi-step workflow.

```mermaid
flowchart TD
    A[User Query] --> B[FastAPI Backend]
    B --> C[Intent Detection]
    C --> D{LangGraph Router}
    D --> E[Triage Agent]
    D --> F[Research Agent]
    D --> G[Lifestyle Agent]
    D --> H[General Agent]
    E --> I[LLM Response]
    F --> I
    G --> I
    H --> I
    I --> J[Response to User]
