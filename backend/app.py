# backend/app.py
import os
import uuid
import json
import time
import threading
from flask import Flask, request, jsonify, send_file, send_from_directory
from flask_cors import CORS
from flask_socketio import SocketIO, emit
from video_processor import VideoProcessor
from ai_analyzer import AIAnalyzer
from clip_generator import ClipGenerator
from subtitle_generator import SubtitleGenerator

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploads')
OUTPUT_FOLDER = os.path.join(os.path.dirname(__file__), 'outputs')
TEMP_FOLDER = os.path.join(os.path.dirname(__file__), 'temp')

for folder in [UPLOAD_FOLDER, OUTPUT_FOLDER, TEMP_FOLDER]:
    os.makedirs(folder, exist_ok=True)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['OUTPUT_FOLDER'] = OUTPUT_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 2 * 1024 * 1024 * 1024  # 2GB

# Store job states
jobs = {}
video_processor = VideoProcessor(TEMP_FOLDER)
ai_analyzer = AIAnalyzer()
clip_generator = ClipGenerator(OUTPUT_FOLDER, TEMP_FOLDER)
subtitle_gen = SubtitleGenerator()


def update_job_status(job_id, status, progress=0, message="", data=None):
    jobs[job_id] = {
        'status': status,
        'progress': progress,
        'message': message,
        'data': data or jobs.get(job_id, {}).get('data'),
        'updated_at': time.time()
    }
    socketio.emit('job_update', {
        'job_id': job_id,
        **jobs[job_id]
    })


@app.route('/api/health', methods=['GET'])
def health_check():
    ollama_status = ai_analyzer.check_ollama_connection()
    return jsonify({
        'status': 'healthy',
        'ollama_connected': ollama_status,
        'version': '1.0.0'
    })


@app.route('/api/upload', methods=['POST'])
def upload_video():
    if 'video' not in request.files:
        return jsonify({'error': 'No video file provided'}), 400

    file = request.files['video']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    job_id = str(uuid.uuid4())
    ext = os.path.splitext(file.filename)[1] or '.mp4'
    filename = f"{job_id}{ext}"
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    file.save(filepath)

    update_job_status(job_id, 'uploaded', 5, 'Video uploaded successfully', {
        'filename': file.filename,
        'filepath': filepath,
        'job_id': job_id
    })

    return jsonify({
        'job_id': job_id,
        'filename': file.filename,
        'status': 'uploaded'
    })


@app.route('/api/upload/youtube', methods=['POST'])
def upload_youtube():
    data = request.get_json()
    url = data.get('url')
    if not url:
        return jsonify({'error': 'No URL provided'}), 400

    job_id = str(uuid.uuid4())
    update_job_status(job_id, 'downloading', 0, 'Starting YouTube download...')

    def download_task():
        try:
            filepath = video_processor.download_youtube(
                url, UPLOAD_FOLDER, job_id,
                lambda p, m: update_job_status(job_id, 'downloading', p, m)
            )
            update_job_status(job_id, 'uploaded', 10, 'Video downloaded successfully', {
                'filename': os.path.basename(filepath),
                'filepath': filepath,
                'job_id': job_id,
                'source_url': url
            })
        except Exception as e:
            update_job_status(job_id, 'error', 0, f'Download failed: {str(e)}')

    thread = threading.Thread(target=download_task)
    thread.start()

    return jsonify({'job_id': job_id, 'status': 'downloading'})


@app.route('/api/process/<job_id>', methods=['POST'])
def process_video(job_id):
    if job_id not in jobs:
        return jsonify({'error': 'Job not found'}), 404

    job = jobs[job_id]
    if job['status'] not in ['uploaded', 'error']:
        return jsonify({'error': f"Cannot process job in state: {job['status']}"}), 400

    options = request.get_json() or {}
    aspect_ratio = options.get('aspect_ratio', '9:16')
    min_duration = options.get('min_duration', 15)
    max_duration = options.get('max_duration', 60)
    num_clips = options.get('num_clips', 10)
    add_subtitles = options.get('add_subtitles', True)
    subtitle_style = options.get('subtitle_style', 'bold')
    auto_reframe = options.get('auto_reframe', True)

    def process_task():
        try:
            filepath = job['data']['filepath']

            # Step 1: Extract audio and get video info
            update_job_status(job_id, 'processing', 15, 'Analyzing video...')
            video_info = video_processor.get_video_info(filepath)
            audio_path = video_processor.extract_audio(filepath, job_id)

            # Step 2: Transcribe audio
            update_job_status(job_id, 'processing', 25, 'Transcribing audio...')
            transcript = subtitle_gen.transcribe(audio_path)

            # Step 3: Detect scenes
            update_job_status(job_id, 'processing', 40, 'Detecting scenes...')
            scenes = video_processor.detect_scenes(filepath)

            # Step 4: AI Analysis for viral moments
            update_job_status(job_id, 'processing', 55, 'AI analyzing for viral moments...')
            viral_clips = ai_analyzer.find_viral_moments(
                transcript, scenes, video_info,
                min_duration=min_duration,
                max_duration=max_duration,
                num_clips=num_clips
            )

            # Step 5: Generate clips
            update_job_status(job_id, 'processing', 70, 'Generating clips...')
            generated_clips = []
            for i, clip_info in enumerate(viral_clips):
                progress = 70 + (25 * (i + 1) / len(viral_clips))
                update_job_status(
                    job_id, 'processing', int(progress),
                    f'Generating clip {i + 1}/{len(viral_clips)}...'
                )

                clip_data = clip_generator.generate_clip(
                    filepath=filepath,
                    start_time=clip_info['start_time'],
                    end_time=clip_info['end_time'],
                    job_id=job_id,
                    clip_index=i,
                    aspect_ratio=aspect_ratio,
                    auto_reframe=auto_reframe,
                    transcript_segments=clip_info.get('segments', []),
                    add_subtitles=add_subtitles,
                    subtitle_style=subtitle_style,
                    virality_score=clip_info.get('virality_score', 0)
                )
                generated_clips.append(clip_data)

            # Step 6: Done
            update_job_status(job_id, 'completed', 100, 'Processing complete!', {
                **job['data'],
                'clips': generated_clips,
                'video_info': video_info,
                'transcript': transcript
            })

        except Exception as e:
            import traceback
            traceback.print_exc()
            update_job_status(job_id, 'error', 0, f'Processing failed: {str(e)}')

    thread = threading.Thread(target=process_task)
    thread.start()

    return jsonify({'job_id': job_id, 'status': 'processing'})


@app.route('/api/job/<job_id>', methods=['GET'])
def get_job_status(job_id):
    if job_id not in jobs:
        return jsonify({'error': 'Job not found'}), 404
    return jsonify({'job_id': job_id, **jobs[job_id]})


@app.route('/api/job/<job_id>/clips', methods=['GET'])
def get_clips(job_id):
    if job_id not in jobs:
        return jsonify({'error': 'Job not found'}), 404
    job = jobs[job_id]
    clips = job.get('data', {}).get('clips', [])
    return jsonify({'clips': clips})


@app.route('/api/clip/<job_id>/<int:clip_index>/download', methods=['GET'])
def download_clip(job_id, clip_index):
    if job_id not in jobs:
        return jsonify({'error': 'Job not found'}), 404

    job = jobs[job_id]
    clips = job.get('data', {}).get('clips', [])
    if clip_index >= len(clips):
        return jsonify({'error': 'Clip not found'}), 404

    clip = clips[clip_index]
    filepath = clip['filepath']
    if os.path.exists(filepath):
        return send_file(filepath, as_attachment=True,
                         download_name=f"clip_{clip_index + 1}.mp4")
    return jsonify({'error': 'File not found'}), 404


@app.route('/api/clip/<job_id>/<int:clip_index>/preview', methods=['GET'])
def preview_clip(job_id, clip_index):
    if job_id not in jobs:
        return jsonify({'error': 'Job not found'}), 404

    job = jobs[job_id]
    clips = job.get('data', {}).get('clips', [])
    if clip_index >= len(clips):
        return jsonify({'error': 'Clip not found'}), 404

    clip = clips[clip_index]
    filepath = clip['filepath']
    if os.path.exists(filepath):
        return send_file(filepath, mimetype='video/mp4')
    return jsonify({'error': 'File not found'}), 404


@app.route('/api/clip/<job_id>/<int:clip_index>/edit', methods=['POST'])
def edit_clip(job_id, clip_index):
    if job_id not in jobs:
        return jsonify({'error': 'Job not found'}), 404

    data = request.get_json()
    job = jobs[job_id]
    clips = job.get('data', {}).get('clips', [])
    if clip_index >= len(clips):
        return jsonify({'error': 'Clip not found'}), 404

    clip = clips[clip_index]
    original_filepath = job['data']['filepath']

    new_start = data.get('start_time', clip['start_time'])
    new_end = data.get('end_time', clip['end_time'])
    aspect_ratio = data.get('aspect_ratio', clip.get('aspect_ratio', '9:16'))
    add_subtitles = data.get('add_subtitles', True)
    subtitle_style = data.get('subtitle_style', 'bold')

    try:
        new_clip_data = clip_generator.generate_clip(
            filepath=original_filepath,
            start_time=new_start,
            end_time=new_end,
            job_id=job_id,
            clip_index=clip_index,
            aspect_ratio=aspect_ratio,
            auto_reframe=True,
            transcript_segments=clip.get('segments', []),
            add_subtitles=add_subtitles,
            subtitle_style=subtitle_style,
            virality_score=clip.get('virality_score', 0)
        )
        clips[clip_index] = new_clip_data
        return jsonify({'clip': new_clip_data})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/settings/ollama', methods=['GET', 'POST'])
def ollama_settings():
    if request.method == 'GET':
        return jsonify({
            'base_url': ai_analyzer.ollama_base_url,
            'model': ai_analyzer.model_name,
            'connected': ai_analyzer.check_ollama_connection()
        })

    data = request.get_json()
    if 'base_url' in data:
        ai_analyzer.ollama_base_url = data['base_url']
    if 'model' in data:
        ai_analyzer.model_name = data['model']

    return jsonify({
        'base_url': ai_analyzer.ollama_base_url,
        'model': ai_analyzer.model_name,
        'connected': ai_analyzer.check_ollama_connection()
    })


@app.route('/api/ollama/models', methods=['GET'])
def get_ollama_models():
    models = ai_analyzer.get_available_models()
    return jsonify({'models': models})


@app.route('/outputs/<path:filename>')
def serve_output(filename):
    return send_from_directory(OUTPUT_FOLDER, filename)


@app.route('/uploads/<path:filename>')
def serve_upload(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)


@socketio.on('connect')
def handle_connect():
    print('Client connected')


@socketio.on('disconnect')
def handle_disconnect():
    print('Client disconnected')


if __name__ == '__main__':
    port = int(os.environ.get('PORT', '5000'))
    socketio.run(app, host='0.0.0.0', port=port, debug=True)