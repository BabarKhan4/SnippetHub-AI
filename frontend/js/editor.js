// frontend/js/editor.js

let currentPreviewClip = null;

function selectRatio(btn) {
    document.querySelectorAll('.ratio-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
}

function selectSubStyle(btn) {
    document.querySelectorAll('.sub-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
}

function updateRange(input) {
    const id = input.id;
    const value = input.value;
    const valSpan = document.getElementById(id + 'Val');
    if (valSpan) {
        if (id.includes('Duration')) {
            valSpan.textContent = value + 's';
        } else {
            valSpan.textContent = value;
        }
    }
}

function getProcessingOptions() {
    const activeRatio = document.querySelector('.ratio-btn.active');
    const activeSubStyle = document.querySelector('.sub-btn.active');

    return {
        aspect_ratio: activeRatio ? activeRatio.dataset.ratio : '9:16',
        min_duration: parseInt(document.getElementById('minDuration').value),
        max_duration: parseInt(document.getElementById('maxDuration').value),
        num_clips: parseInt(document.getElementById('numClips').value),
        add_subtitles: activeSubStyle ? activeSubStyle.dataset.style !== 'none' : true,
        subtitle_style: activeSubStyle ? activeSubStyle.dataset.style : 'bold',
        auto_reframe: document.getElementById('autoReframe').checked
    };
}

function openClipPreview(jobId, clip, index) {
    currentPreviewClip = { jobId, clip, index };

    const modal = document.getElementById('clipModal');
    const video = document.getElementById('previewVideo');
    const source = document.getElementById('previewSource');

    source.src = API.getPreviewUrl(jobId, index);
    video.load();

    document.getElementById('modalScore').textContent = clip.virality_score || 0;
    document.getElementById('modalTitle').textContent = clip.title || `Clip ${index + 1}`;
    document.getElementById('modalDescription').textContent = clip.description || '';
    document.getElementById('modalDuration').textContent = formatDuration(clip.duration);
    document.getElementById('modalRatio').textContent = clip.aspect_ratio || '9:16';
    document.getElementById('modalSize').textContent = (clip.file_size_mb || 0).toFixed(1) + ' MB';

    // Transcript
    const transcriptEl = document.getElementById('modalTranscript');
    if (clip.segments && clip.segments.length > 0) {
        transcriptEl.innerHTML = clip.segments.map(s =>
            `<span style="color: var(--text-primary)">${s.text}</span>`
        ).join(' ');
    } else {
        transcriptEl.innerHTML = '<em style="color: var(--text-muted)">No transcript available</em>';
    }

    modal.classList.remove('hidden');
}

function closeModal() {
    document.getElementById('clipModal').classList.add('hidden');
    const video = document.getElementById('previewVideo');
    video.pause();
}

function downloadCurrentClip() {
    if (currentPreviewClip) {
        API.downloadClip(currentPreviewClip.jobId, currentPreviewClip.index);
    }
}

function editClip() {
    showToast('Clip editing - adjust timestamps and regenerate', 'info');
    // Future: open timeline editor
}

function downloadAll() {
    if (!window.currentJobId || !window.currentClips) return;

    window.currentClips.forEach((clip, index) => {
        setTimeout(() => {
            API.downloadClip(window.currentJobId, index);
        }, index * 500);
    });

    showToast(`Downloading ${window.currentClips.length} clips...`, 'info');
}

function formatDuration(seconds) {
    if (!seconds) return '0:00';
    const m = Math.floor(seconds / 60);
    const s = Math.floor(seconds % 60);
    return `${m}:${s.toString().padStart(2, '0')}`;
}

function renderClips(clips, jobId) {
    const grid = document.getElementById('clipsGrid');
    grid.innerHTML = '';

    window.currentClips = clips;

    clips.forEach((clip, index) => {
        const scoreClass = clip.virality_score >= 70 ? 'high' :
                          clip.virality_score >= 40 ? 'medium' : 'low';

        const thumbnailUrl = clip.thumbnail ? API.getThumbnailUrl(clip.thumbnail) : '';

        const card = document.createElement('div');
        card.className = 'clip-card';
        card.innerHTML = `
            <div class="clip-thumbnail" onclick="openClipPreview('${jobId}', ${JSON.stringify(clip).replace(/'/g, "\\'").replace(/"/g, '&quot;')}, ${index})">
                ${thumbnailUrl ?
                    `<img src="${thumbnailUrl}" alt="Clip ${index + 1}" onerror="this.parentElement.innerHTML='<div class=\\'clip-thumbnail-placeholder\\'><i class=\\'fas fa-video\\'></i></div>'">`
                    :
                    `<div class="clip-thumbnail-placeholder"><i class="fas fa-video"></i></div>`
                }
                <div class="clip-play-overlay">
                    <div class="play-button">
                        <i class="fas fa-play"></i>
                    </div>
                </div>
                <div class="clip-score-badge ${scoreClass}">
                    <i class="fas fa-fire"></i> ${clip.virality_score}
                </div>
                <div class="clip-duration-badge">
                    ${formatDuration(clip.duration)}
                </div>
            </div>
            <div class="clip-info">
                <div class="clip-title">${clip.title || `Clip ${index + 1}`}</div>
                <div class="clip-desc">${clip.description || clip.hook || ''}</div>
                <div class="clip-actions">
                    <button class="clip-action-btn" onclick="event.stopPropagation(); openClipPreview('${jobId}', ${JSON.stringify(clip).replace(/'/g, "\\'").replace(/"/g, '&quot;')}, ${index})">
                        <i class="fas fa-play"></i> Preview
                    </button>
                    <button class="clip-action-btn download" onclick="event.stopPropagation(); API.downloadClip('${jobId}', ${index})">
                        <i class="fas fa-download"></i> Download
                    </button>
                </div>
            </div>
        `;

        grid.appendChild(card);
    });
}