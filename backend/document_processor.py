import os
import re
from PyPDF2 import PdfReader
from docx import Document
from sentence_transformers import SentenceTransformer

# Load the sentence transformer model
model = SentenceTransformer('all-MiniLM-L6-v2')

def extract_text_from_file(file_path: str) -> str:
    """Extract text from PDF, DOCX, or TXT files."""
    ext = os.path.splitext(file_path)[1].lower()
    if ext == '.pdf':
        reader = PdfReader(file_path)
        text = ""
        for page in reader.pages:
            page_text = page.extract_text()

            # Aggressive cleaning: remove all repetitive headers and page markers
            # Remove patterns like "CNS PYQs Page X"
            page_text = re.sub(r'CNS PYQs Page \d+', '', page_text, flags=re.IGNORECASE)
            page_text = re.sub(r'Page \d+', '', page_text, flags=re.IGNORECASE)
            page_text = re.sub(r'CNS PYQs', '', page_text, flags=re.IGNORECASE)
            page_text = re.sub(r'PYQs', '', page_text, flags=re.IGNORECASE)

            # Remove date and time stamps
            page_text = re.sub(r'\d{1,2} \w+ \d{4} \d{2}:\d{2}', '', page_text)
            page_text = re.sub(r'\d{2}:\d{2}', '', page_text)

            # Clean up extra whitespace and newlines
            page_text = re.sub(r'\n+', '\n', page_text)
            page_text = re.sub(r' +', ' ', page_text)

            # Split into lines and filter out very short or meaningless lines
            lines = page_text.split('\n')
            cleaned_lines = []

            for line in lines:
                line = line.strip()
                # Skip lines that are too short or contain only numbers/symbols
                if len(line) < 10:
                    continue
                if not re.search(r'[a-zA-Z]', line):  # Must contain letters
                    continue
                cleaned_lines.append(line)

            # Join and add to main text if meaningful content exists
            page_content = '\n'.join(cleaned_lines)
            if len(page_content.strip()) > 200:  # Higher threshold
                text += page_content.strip() + '\n\n'

        return text
    elif ext == '.docx':
        doc = Document(file_path)
        text = ""
        for para in doc.paragraphs:
            text += para.text + "\n"
        return text
    elif ext == '.txt':
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    else:
        raise ValueError(f"Unsupported file type: {ext}")

def chunk_text(text: str, chunk_size: int = 1000) -> list:
    """Chunk text into smaller pieces."""
    words = text.split()
    chunks = []
    current_chunk = []
    current_length = 0
    for word in words:
        if current_length + len(word) > chunk_size:
            chunks.append(" ".join(current_chunk))
            current_chunk = [word]
            current_length = len(word)
        else:
            current_chunk.append(word)
            current_length += len(word) + 1  # +1 for space
    if current_chunk:
        chunks.append(" ".join(current_chunk))
    return chunks

def generate_embedding(text: str) -> list:
    """Generate embedding using Sentence Transformers."""
    embedding = model.encode(text)
    return embedding.tolist()
