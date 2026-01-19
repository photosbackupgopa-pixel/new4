import chromadb
from chromadb.utils import embedding_functions

# Initialize ChromaDB client
# We'll use a local persistent path
PERSIST_DIRECTORY = "chroma_db"

def init_db():
    print("Initializing ChromaDB...")
    client = chromadb.PersistentClient(path=PERSIST_DIRECTORY)
    
    # Check if collection exists, delete if so to reset (for demo purposes)
    try:
        client.delete_collection("drug_safety")
    except ValueError:
        pass
        
    collection = client.create_collection(name="drug_safety")

    # Sample Medical Safety Data
    # ID, Knowledge Base Text, Metadata
    documents = [
        "Paracetamol (Acetaminophen) can cause liver damage if overdosed. The maximum recommended daily dose for adults is 4000mg (4 grams). Common side effects include nausea.",
        "Ibuprofen is a standard NSAID. The maximum daily dose for adults is 3200mg, but 1200mg is typical for over-the-counter use. Long-term use can cause stomach ulcers.",
        "Amoxicillin is a penicillin antibiotic. Standard dosage is 250mg to 500mg every 8 hours. Can cause allergic reactions in sensitive individuals.",
        "Metformin is used for Type 2 diabetes. Interaction warning: Contrast dyes used in imaging can cause kidney issues if taken with Metformin. Standard maintenance dose is often 2000mg/day max.",
        "Lisinopril is used for blood pressure. Can cause dry cough or dizziness. Max dose is typically 80mg/day, but commonly 10-40mg/day. Interaction: Avoid potassium supplements."
    ]
    
    ids = ["para_001", "ibu_002", "amox_003", "met_004", "lis_005"]
    
    metadatas = [
        {"drug": "Paracetamol", "max_dose": "4000mg"},
        {"drug": "Ibuprofen", "max_dose": "3200mg"},
        {"drug": "Amoxicillin", "max_dose": "1500mg"},
        {"drug": "Metformin", "max_dose": "2000mg"},
        {"drug": "Lisinopril", "max_dose": "80mg"}
    ]

    # Add data
    collection.add(
        documents=documents,
        metadatas=metadatas,
        ids=ids
    )
    
    print(f"ChromaDB initialized with {len(documents)} drug safety records.")

if __name__ == "__main__":
    init_db()
