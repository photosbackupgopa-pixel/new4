import os
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
# Initialize Embeddings
# Initialize Embeddings
# Using OpenAI Embeddings (via OpenRouter)
from langchain_openai import OpenAIEmbeddings
embeddings = OpenAIEmbeddings(
     model="text-embedding-3-small",
     openai_api_key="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",
     openai_api_base="https://openrouter.ai/api/v1"
)

def init_db():
    print("Initializing FAISS Vector Store...")
    
    # Sample Medical Safety Data
    data = [
        {"text": "Paracetamol (Acetaminophen) can cause liver damage if overdosed. The maximum recommended daily dose for adults is 4000mg (4 grams). Common side effects include nausea.", "metadata": {"drug": "Paracetamol", "max_dose": "4000mg"}},
        {"text": "Ibuprofen is a standard NSAID. The maximum daily dose for adults is 3200mg, but 1200mg is typical for over-the-counter use. Long-term use can cause stomach ulcers.", "metadata": {"drug": "Ibuprofen", "max_dose": "3200mg"}},
        {"text": "Amoxicillin is a penicillin antibiotic. Standard dosage is 250mg to 500mg every 8 hours. Can cause allergic reactions in sensitive individuals.", "metadata": {"drug": "Amoxicillin", "max_dose": "1500mg"}},
        {"text": "Metformin is used for Type 2 diabetes. Interaction warning: Contrast dyes used in imaging can cause kidney issues if taken with Metformin. Standard maintenance dose is often 2000mg/day max.", "metadata": {"drug": "Metformin", "max_dose": "2000mg"}},
        {"text": "Lisinopril is used for blood pressure. Can cause dry cough or dizziness. Max dose is typically 80mg/day, but commonly 10-40mg/day. Interaction: Avoid potassium supplements.", "metadata": {"drug": "Lisinopril", "max_dose": "80mg"}}
    ]
    
    docs = [Document(page_content=item["text"], metadata=item["metadata"]) for item in data]
    
    try:
        vectorstore = FAISS.from_documents(docs, embeddings)
        vectorstore.save_local("faiss_index")
        print(f"FAISS index saved with {len(docs)} drug safety records.")
    except Exception as e:
        print(f"Error initializing FAISS: {e}")
        print("NOTE: Your API Key may not have permissions for Embeddings or is out of credits (401).")
        print("RAG features will not work until a valid OPENAI_API_KEY is provided.")
        # Create empty/dummy index to prevent app crash?
        # For now, just exit. Users must fix key.


if __name__ == "__main__":
    init_db()
