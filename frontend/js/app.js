// frontend/js/app.js

// Global state
window.currentJobId = null;
window.currentClips = [];

// Initialize app
document.addEventListener('DOMContentLoaded', () => {
    API.init();
    initUpload();
    checkOllamaStatus();

    // Periodic health check
    setInterval(checkOllamaStatus, 30000);
});

// Check Ollama connection status
async function checkOllamaStatus() {
    try {
        const health = await API.checkHealth();
        const statusEl = document.getElementById('ollamaStatus');
        const statusText = statusEl.querySelector('.status-text');

        if (health.ollama_connected) {
            statusEl.className = 'ollama-status connected';
            statusText.textContent = 'Ollama Connected';
        } else {
            statusEl.className = 'ollama-status disconnected';
            statusText.textContent = 'Ollama Disconnected';
        }
    } catch {
        const statusEl = document.getElementById('ollamaStatus');
        const statusText = statusEl.querySelector('.status-text');
        statusEl.className = 'ollama-status disconnected';
        statusText.textContent = 'Backend Offline';
    }
}

// Handle WebSocket job updates
window.handleJobUpdate = function(data) {
    if (data.job_id !== window.currentJobId) return;

    updateProgress(data.progress, data.message, data.status);

    if (data.status === 'completed') {
        onProcessingComplete(data);
    } else if (data.status === 'error') {
        onProcessingError(data.message);
    }
};

// Start processing video
async function startProcessing() {
    if (!window.currentJobId) {
        showToast('No video uploaded', 'error');
        return;
    }

    const options = getProcessingOptions();

    // Show progress section
    document.getElementById('optionsPanel').classList.add('hidden');
    document.getElementById('progressSection').classList.remove('hidden');
    document.getElementById('resultsSection').classList.add('hidden');

    updateProgress(10, 'Starting processing...', 'processing');

    try {
        const result = await API.processVideo(window.currentJobId, options);
        if (result.error) {
            onProcessingError(result.error);
        }
    } catch (e) {
        onProcessingError('Failed to start processing. Is the backend running?');
    }

    // Fallback polling in case WebSocket doesn't work
    startPolling(window.currentJobId);
}

function startPolling(jobId) {
    const pollInterval = setInterval(async () => {
        try {
            const status = await API.getJobStatus(jobId);

            if (status.status === 'completed') {
                clearInterval(pollInterval);
                onProcessingComplete(status);
            } else if (status.status === 'error') {
                clearInterval(pollInterval);
                onProcessingError(status.message);
            } else {
                updateProgress(status.progress, status.message, status.status);
            }
        } catch (e) {
            // Continue polling
        }
    }, 3000);

    // Stop polling after 30 minutes
    setTimeout(() => clearInterval(pollInterval), 30 * 60 * 1000);
}

function updateProgress(progress, message, status) {
    const progressBar = document.getElementById('progressBar');
    const progressTitle = document.getElementById('progressTitle');
    const progressMessage = document.getElementById('progressMessage');

    progressBar.style.width = `${progress}%`;
    if (message) progressMessage.textContent = message;

    // Update step indicators
    const steps = {
        'step-upload': progress >= 5,
        'step-analyze': progress >= 15,
        'step-transcribe': progress >= 25,
        'step-detect': progress >= 40,
        'step-ai': progress >= 55,
        'step-generate': progress >= 70,
    };

    Object.entries(steps).forEach(([stepId, isDone]) => {
        const stepEl = document.getElementById(stepId);
        if (stepEl) {
            stepEl.className = isDone ? 'step done' : 'step';
            stepEl.querySelector('i').className = isDone ?
                'fas fa-check-circle' : 'fas fa-circle';
        }
    });

    // Update currently active step
    const currentStep = progress < 15 ? 'step-upload' :
                       progress < 25 ? 'step-analyze' :
                       progress < 40 ? 'step-transcribe' :
                       progress < 55 ? 'step-detect' :
                       progress < 70 ? 'step-ai' : 'step-generate';

    const currentStepEl = document.getElementById(currentStep);
    if (currentStepEl && !currentStepEl.classList.contains('done')) {
        currentStepEl.classList.add('active');
    }

    if (status === 'processing') {
        progressTitle.textContent = 'Processing your video...';
    }
}

function onProcessingComplete(data) {
    updateProgress(100, 'Processing complete!', 'completed');

    setTimeout(() => {
        document.getElementById('progressSection').classList.add('hidden');
        document.getElementById('resultsSection').classList.remove('hidden');
        document.getElementById('hero').style.minHeight = 'auto';

        const clips = data.data?.clips || [];
        renderClips(clips, window.currentJobId);
        showToast(`Generated ${clips.length} viral clips!`, 'success');

        // Scroll to results
        document.getElementById('resultsSection').scrollIntoView({ behavior: 'smooth' });
    }, 1000);
}

function onProcessingError(message) {
    document.getElementById('progressSection').classList.add('hidden');
    document.getElementById('optionsPanel').classList.remove('hidden');
    showToast(`Error: ${message}`, 'error');
}

// Reset everything
function resetUpload() {
    window.currentJobId = null;
    window.currentClips = [];
    currentFile = null;

    document.getElementById('uploadSection').classList.remove('hidden');
    document.getElementById('optionsPanel').classList.add('hidden');
    document.getElementById('progressSection').classList.add('hidden');
    document.getElementById('resultsSection').classList.add('hidden');
    document.getElementById('hero').style.minHeight = '100vh';

    // Reset file input
    const fileInput = document.getElementById('fileInput');
    if (fileInput) fileInput.value = '';

    // Reset YouTube URL
    const youtubeUrl = document.getElementById('youtubeUrl');
    if (youtubeUrl) youtubeUrl.value = '';

    // Reset drop zone
    const dropZone = document.getElementById('dropZone');
    if (dropZone) {
        dropZone.innerHTML = `
            <div class="drop-zone-content">
                <div class="drop-icon">
                    <i class="fas fa-cloud-arrow-up"></i>
                </div>
                <h3>Drag & drop your video here</h3>
                <p>or click to browse files</p>
                <p class="file-types">MP4, MOV, AVI, MKV, WebM • Max 2GB</p>
            </div>
        `;
        initUpload();
    }

    window.scrollTo({ top: 0, behavior: 'smooth' });
}

// Settings
function openSettings() {
    document.getElementById('settingsModal').classList.remove('hidden');
    loadSettings();
}

function closeSettings() {
    document.getElementById('settingsModal').classList.add('hidden');
}

async function loadSettings() {
    try {
        const settings = await API.getOllamaSettings();
        document.getElementById('ollamaUrl').value = settings.base_url || 'http://localhost:11434';

        // Load models
        await refreshModels();

        if (settings.model) {
            document.getElementById('ollamaModel').value = settings.model;
        }
    } catch (e) {
        console.error('Failed to load settings:', e);
    }
}

async function refreshModels() {
    try {
        const result = await API.getOllamaModels();
        const select = document.getElementById('ollamaModel');
        const currentValue = select.value;

        select.innerHTML = '';
        if (result.models && result.models.length > 0) {
            result.models.forEach(model => {
                const option = document.createElement('option');
                option.value = model;
                option.textContent = model;
                select.appendChild(option);
            });
            if (currentValue && result.models.includes(currentValue)) {
                select.value = currentValue;
            }
        } else {
            const option = document.createElement('option');
            option.value = 'llama3.1:8b';
            option.textContent = 'llama3.1:8b (default)';
            select.appendChild(option);
        }
    } catch (e) {
        console.error('Failed to refresh models:', e);
    }
}

async function testOllamaConnection() {
    const resultEl = document.getElementById('connectionResult');
    resultEl.textContent = 'Testing...';
    resultEl.style.color = 'var(--text-secondary)';

    try {
        const health = await API.checkHealth();
        if (health.ollama_connected) {
            resultEl.textContent = '✓ Connected successfully!';
            resultEl.style.color = 'var(--success)';
        } else {
            resultEl.textContent = '✗ Ollama not reachable';
            resultEl.style.color = 'var(--error)';
        }
    } catch {
        resultEl.textContent = '✗ Backend server not reachable';
        resultEl.style.color = 'var(--error)';
    }
}

async function saveSettings() {
    const ollamaUrl = document.getElementById('ollamaUrl').value;
    const ollamaModel = document.getElementById('ollamaModel').value;
    const apiUrl = document.getElementById('apiUrl').value;

    // Save API URL locally
    localStorage.setItem('apiUrl', apiUrl);
    API.baseUrl = apiUrl;

    try {
        await API.updateOllamaSettings({
            base_url: ollamaUrl,
            model: ollamaModel
        });
        showToast('Settings saved!', 'success');
        closeSettings();
        checkOllamaStatus();
    } catch (e) {
        showToast('Failed to save settings', 'error');
    }
}

// Toast notifications
function showToast(message, type = 'info') {
    let container = document.querySelector('.toast-container');
    if (!container) {
        container = document.createElement('div');
        container.className = 'toast-container';
        document.body.appendChild(container);
    }

    const icons = {
        success: 'fas fa-check-circle',
        error: 'fas fa-exclamation-circle',
        info: 'fas fa-info-circle'
    };

    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `<i class="${icons[type] || icons.info}"></i> ${message}`;
    container.appendChild(toast);

    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(100%)';
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

// Close modal on overlay click
document.addEventListener('click', (e) => {
    if (e.target.classList.contains('modal-overlay')) {
        e.target.classList.add('hidden');
        const video = document.getElementById('previewVideo');
        if (video) video.pause();
    }
});

// Keyboard shortcuts
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        document.querySelectorAll('.modal-overlay').forEach(m => m.classList.add('hidden'));
        const video = document.getElementById('previewVideo');
        if (video) video.pause();
    }
});