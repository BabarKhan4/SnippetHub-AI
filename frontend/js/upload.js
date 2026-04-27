// frontend/js/upload.js

let currentFile = null;

function initUpload() {
    const dropZone = document.getElementById('dropZone');
    const fileInput = document.getElementById('fileInput');

    if (!dropZone || !fileInput) return;

    // Click to browse
    dropZone.addEventListener('click', () => fileInput.click());

    // File selected
    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            handleFile(e.target.files[0]);
        }
    });

    // Drag and drop events
    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, preventDefaults);
    });

    ['dragenter', 'dragover'].forEach(eventName => {
        dropZone.addEventListener(eventName, () => dropZone.classList.add('drag-over'));
    });

    ['dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, () => dropZone.classList.remove('drag-over'));
    });

    dropZone.addEventListener('drop', (e) => {
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            handleFile(files[0]);
        }
    });
}

function preventDefaults(e) {
    e.preventDefault();
    e.stopPropagation();
}

async function handleFile(file) {
    // Validate file
    const validTypes = ['video/mp4', 'video/quicktime', 'video/x-msvideo', 'video/x-matroska', 'video/webm', 'video/avi'];
    if (!file.type.startsWith('video/') && !validTypes.includes(file.type)) {
        showToast('Please select a valid video file', 'error');
        return;
    }

    if (file.size > 2 * 1024 * 1024 * 1024) {
        showToast('File too large. Maximum size is 2GB', 'error');
        return;
    }

    currentFile = file;
    showToast(`Uploading: ${file.name}`, 'info');

    try {
        // Show uploading state
        const dropZone = document.getElementById('dropZone');
        const originalContent = dropZone.innerHTML;
        dropZone.innerHTML = `
            <div class="drop-zone-content">
                <div class="spinner" style="margin: 0 auto 1rem;"></div>
                <h3>Uploading ${file.name}...</h3>
                <p>${formatFileSize(file.size)}</p>
            </div>
        `;

        const result = await API.uploadFile(file);

        if (result.error) {
            showToast(result.error, 'error');
            dropZone.innerHTML = originalContent;
            return;
        }

        window.currentJobId = result.job_id;
        showOptions(file.name);
        showToast('Video uploaded successfully!', 'success');

    } catch (e) {
        showToast('Upload failed. Check if the backend server is running.', 'error');
        console.error('Upload error:', e);
    }
}

async function fetchYouTube() {
    const urlInput = document.getElementById('youtubeUrl');
    const url = urlInput.value.trim();

    if (!url) {
        showToast('Please enter a YouTube URL', 'error');
        return;
    }

    // Basic YouTube URL validation
    const ytRegex = /^(https?:\/\/)?(www\.)?(youtube\.com\/(watch\?v=|shorts\/)|youtu\.be\/)/;
    if (!ytRegex.test(url)) {
        showToast('Please enter a valid YouTube URL', 'error');
        return;
    }

    const fetchBtn = document.getElementById('fetchBtn');
    fetchBtn.disabled = true;
    fetchBtn.innerHTML = '<div class="spinner" style="width:20px;height:20px;border-width:2px;"></div> Fetching...';

    try {
        const result = await API.uploadYouTube(url);

        if (result.error) {
            showToast(result.error, 'error');
            fetchBtn.disabled = false;
            fetchBtn.innerHTML = '<i class="fas fa-download"></i> Fetch Video';
            return;
        }

        window.currentJobId = result.job_id;
        showToast('Downloading video from YouTube...', 'info');

        // Poll for download completion
        const checkDownload = setInterval(async () => {
            try {
                const status = await API.getJobStatus(result.job_id);
                if (status.status === 'uploaded') {
                    clearInterval(checkDownload);
                    showOptions(status.data?.filename || 'YouTube Video');
                    showToast('Video downloaded successfully!', 'success');
                    fetchBtn.disabled = false;
                    fetchBtn.innerHTML = '<i class="fas fa-download"></i> Fetch Video';
                } else if (status.status === 'error') {
                    clearInterval(checkDownload);
                    showToast(status.message || 'Download failed', 'error');
                    fetchBtn.disabled = false;
                    fetchBtn.innerHTML = '<i class="fas fa-download"></i> Fetch Video';
                }
            } catch (e) {
                // Continue polling
            }
        }, 2000);

    } catch (e) {
        showToast('Failed to fetch video. Check backend server.', 'error');
        fetchBtn.disabled = false;
        fetchBtn.innerHTML = '<i class="fas fa-download"></i> Fetch Video';
    }
}

function showOptions(filename) {
    document.getElementById('uploadSection').classList.add('hidden');
    document.getElementById('optionsPanel').classList.remove('hidden');
    document.getElementById('uploadedFileName').textContent = filename;
}

function switchTab(tab) {
    document.querySelectorAll('.upload-tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.upload-content').forEach(c => c.classList.remove('active'));

    document.querySelector(`[data-tab="${tab}"]`).classList.add('active');
    document.getElementById(tab === 'file' ? 'fileUpload' : 'youtubeUpload').classList.add('active');
}

function formatFileSize(bytes) {
    if (bytes >= 1073741824) return (bytes / 1073741824).toFixed(2) + ' GB';
    if (bytes >= 1048576) return (bytes / 1048576).toFixed(2) + ' MB';
    if (bytes >= 1024) return (bytes / 1024).toFixed(2) + ' KB';
    return bytes + ' bytes';
}