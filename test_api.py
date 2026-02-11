import requests

# Test upload
with open('sample_document.txt', 'rb') as f:
    files = {'file': f}
    response = requests.post('http://localhost:8000/upload', files=files)
    print("Upload response:", response.json())

# Test query
query_data = {"query": "What is the AI Document Intelligence system?"}
response = requests.post('http://localhost:8000/query', json=query_data)
print("Query response:", response.json())
