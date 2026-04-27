// frontend/js/api.js

var API = window.API = {
	baseUrl: localStorage.getItem('apiUrl') || 'http://localhost:5001',
	socket: null,

	init() {
		localStorage.setItem('apiUrl', this.baseUrl);

		if (typeof io === 'function') {
			this.socket = io(this.baseUrl, { transports: ['websocket', 'polling'] });
			this.socket.on('job_update', (data) => {
				if (typeof window.handleJobUpdate === 'function') {
					window.handleJobUpdate(data);
				}
			});
		}
	},

	async request(path, options = {}) {
		const response = await fetch(`${this.baseUrl}${path}`, {
			headers: {
				'Content-Type': 'application/json',
				...(options.headers || {})
			},
			...options
		});

		const contentType = response.headers.get('content-type') || '';
		const data = contentType.includes('application/json')
			? await response.json()
			: await response.text();

		if (!response.ok) {
			throw new Error(data?.error || data || `Request failed: ${response.status}`);
		}

		return data;
	},

	async checkHealth() {
		return this.request('/api/health');
	},

	async uploadFile(file) {
		const formData = new FormData();
		formData.append('video', file);

		const response = await fetch(`${this.baseUrl}/api/upload`, {
			method: 'POST',
			body: formData
		});

		return response.json();
	},

	async uploadYouTube(url) {
		return this.request('/api/upload/youtube', {
			method: 'POST',
			body: JSON.stringify({ url })
		});
	},

	async processVideo(jobId, options) {
		return this.request(`/api/process/${jobId}`, {
			method: 'POST',
			body: JSON.stringify(options)
		});
	},

	async getJobStatus(jobId) {
		return this.request(`/api/job/${jobId}`);
	},

	async getOllamaSettings() {
		return this.request('/api/settings/ollama');
	},

	async updateOllamaSettings(settings) {
		return this.request('/api/settings/ollama', {
			method: 'POST',
			body: JSON.stringify(settings)
		});
	},

	async getOllamaModels() {
		return this.request('/api/ollama/models');
	},

	getPreviewUrl(jobId, index) {
		return `${this.baseUrl}/api/clip/${jobId}/${index}/preview`;
	},

	getThumbnailUrl(path) {
		if (!path) return '';
		if (path.startsWith('http://') || path.startsWith('https://')) return path;
		return `${this.baseUrl}${path.startsWith('/') ? '' : '/'}${path}`;
	},

	downloadClip(jobId, index) {
		window.open(`${this.baseUrl}/api/clip/${jobId}/${index}/download`, '_blank');
	}
};
