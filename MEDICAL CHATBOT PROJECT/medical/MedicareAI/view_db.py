import sqlite3
import os

db_path = os.path.join('instance', 'database.db')

def view_table(cursor, table_name):
    print(f"\n--- Table: {table_name} ---")
    try:
        cursor.execute(f"SELECT * FROM {table_name}")
        rows = cursor.fetchall()
        
        # Fetch column names
        cursor.execute(f"PRAGMA table_info({table_name})")
        columns = [col[1] for col in cursor.fetchall()]
        
        print(f"Columns: {columns}")
        if not rows:
            print("No data found.")
        for row in rows:
            print(row)
    except sqlite3.OperationalError as e:
        print(f"Error reading table {table_name}: {e}")

def main():
    if not os.path.exists(db_path):
        print(f"Database not found at {db_path}")
        return

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Get all tables
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = [t[0] for t in cursor.fetchall()]
    
    for table in tables:
        view_table(cursor, table)
        
    conn.close()

if __name__ == "__main__":
    main()
