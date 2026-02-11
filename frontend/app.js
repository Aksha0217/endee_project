const API_BASE = 'http://localhost:8000';

function showStatus(message, type = 'info', elementId = 'uploadStatus') {
    const element = document.getElementById(elementId);
    element.innerHTML = `<div class="alert alert-${type} animate__animated animate__fadeIn">${message}</div>`;
    setTimeout(() => element.innerHTML = '', 5000);
}

async function uploadFile(file) {
    const formData = new FormData();
    formData.append('file', file);

    try {
        const response = await fetch(`${API_BASE}/upload`, {
            method: 'POST',
            body: formData
        });

        if (response.ok) {
            const result = await response.json();
            showStatus(result.message, 'success');
        } else {
            const error = await response.json();
            showStatus(error.detail, 'danger');
        }
    } catch (error) {
        showStatus('Upload failed: ' + error.message, 'danger');
    }
}

document.getElementById('fileInput').addEventListener('change', async (e) => {
    const files = e.target.files;
    for (let file of files) {
        await uploadFile(file);
    }
});

// Drag and drop functionality
const uploadArea = document.getElementById('uploadArea');

uploadArea.addEventListener('dragover', (e) => {
    e.preventDefault();
    uploadArea.classList.add('bg-light');
});

uploadArea.addEventListener('dragleave', () => {
    uploadArea.classList.remove('bg-light');
});

uploadArea.addEventListener('drop', async (e) => {
    e.preventDefault();
    uploadArea.classList.remove('bg-light');

    const files = e.dataTransfer.files;
    for (let file of files) {
        await uploadFile(file);
    }
});

async function askQuestion() {
    const query = document.getElementById('queryInput').value.trim();
    if (!query) {
        showStatus('Please enter a question', 'warning', 'queryStatus');
        return;
    }

    document.getElementById('queryStatus').innerHTML = '<div class="spinner-border text-primary" role="status"><span class="visually-hidden">Loading...</span></div>';

    try {
        const response = await fetch(`${API_BASE}/query`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ query })
        });

        if (response.ok) {
            const result = await response.json();
            document.getElementById('answerText').innerHTML = result.answer;
            document.getElementById('sources').textContent = result.sources.join(', ');
            document.getElementById('resultsSection').style.display = 'block';
            document.getElementById('resultsSection').scrollIntoView({ behavior: 'smooth' });
        } else {
            const error = await response.json();
            showStatus(error.detail, 'danger', 'queryStatus');
        }
    } catch (error) {
        showStatus('Query failed: ' + error.message, 'danger', 'queryStatus');
    } finally {
        document.getElementById('queryStatus').innerHTML = '';
    }
}

// Allow Enter key to submit query
document.getElementById('queryInput').addEventListener('keypress', (e) => {
    if (e.key === 'Enter') {
        askQuestion();
    }
});
