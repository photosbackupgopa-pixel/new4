# Medicare AI

A local, privacy-focused medical assistant using Llama 3.2 via Ollama, LangChain, and Flask.

## Prerequisites

- **Python 3.10+** installed on your system.
- **Ollama** installed and running. [Download Ollama](https://ollama.com)

## Installation

1.  **Navigate to the project directory:**
    ```bash
    cd c:\medical\MedicareAI
    ```

2.  **Install dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

## Setup

1.  **Start Ollama and pull the model:**
    Open a separate terminal and run:
    ```bash
    ollama run llama3.2
    ```
    Keep this terminal open while using the app.

2.  **Initialize the Vector Database:**
    Build the local FAISS index for RAG (Retrieval-Augmented Generation):
    ```bash
    python init_vectorstore.py
    ```
    This will create a `faiss_index` folder.

## Running the Application

1.  **Start the Flask server:**
    ```bash
    python app.py
    ```

2.  **Access the App:**
    Open your browser and go to:
    [http://localhost:5000](http://localhost:5000)

## Simulation Mode (Optional)

If you cannot run Ollama locally, you can enable "Simulation Mode" to test the UI and logic flow with mock responses.

1.  Open `app.py`.
2.  Change line 16 to:
    ```python
    USE_MOCK_AI = True
    ```
3.  Restart the application.
