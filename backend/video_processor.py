# backend/video_processor.py
import os
import json
import subprocess
from moviepy.editor import VideoFileClip
import yt_dlp


class VideoProcessor:
    def __init__(self, temp_folder):
        self.temp_folder = temp_folder

    def get_video_info(self, filepath):
        """Extract video metadata."""
        try:
            clip = VideoFileClip(filepath)
            info = {
                'duration': clip.duration,
                'fps': clip.fps,
                'width': clip.w,
                'height': clip.h,
                'aspect_ratio': f"{clip.w}:{clip.h}",
                'size_mb': os.path.getsize(filepath) / (1024 * 1024)
            }
            clip.close()
            return info
        except Exception as e:
            print(f"Error getting video info: {e}")
            return {
                'duration': 0,
                'fps': 30,
                'width': 1920,
                'height': 1080,
                'aspect_ratio': '16:9',
                'size_mb': 0
            }

    def extract_audio(self, filepath, job_id):
        """Extract audio from video for transcription."""
        audio_path = os.path.join(self.temp_folder, f"{job_id}_audio.wav")
        try:
            clip = VideoFileClip(filepath)
            clip.audio.write_audiofile(
                audio_path,
                fps=16000,
                nbytes=2,
                codec='pcm_s16le',
                logger=None
            )
            clip.close()
        except Exception as e:
            print(f"MoviePy audio extraction failed: {e}, trying ffmpeg...")
            subprocess.run([
                'ffmpeg', '-i', filepath, '-ar', '16000',
                '-ac', '1', '-y', audio_path
            ], capture_output=True)
        return audio_path

    def detect_scenes(self, filepath):
        """Detect scene changes in the video."""
        scenes = []
        try:
            from scenedetect import detect, ContentDetector, AdaptiveDetector
            scene_list = detect(filepath, ContentDetector(threshold=27.0))
            for i, scene in enumerate(scene_list):
                scenes.append({
                    'index': i,
                    'start_time': scene[0].get_seconds(),
                    'end_time': scene[1].get_seconds(),
                    'duration': scene[1].get_seconds() - scene[0].get_seconds()
                })
        except Exception as e:
            print(f"Scene detection failed: {e}")
            # Fallback: create scenes every 30 seconds
            try:
                clip = VideoFileClip(filepath)
                duration = clip.duration
                clip.close()
                interval = 30
                for i in range(0, int(duration), interval):
                    scenes.append({
                        'index': i // interval,
                        'start_time': float(i),
                        'end_time': min(float(i + interval), duration),
                        'duration': min(float(interval), duration - i)
                    })
            except:
                scenes = [{'index': 0, 'start_time': 0, 'end_time': 60, 'duration': 60}]

        return scenes

    def download_youtube(self, url, output_folder, job_id, progress_callback=None):
        """Download YouTube video using yt-dlp."""
        output_path = os.path.join(output_folder, f"{job_id}.mp4")

        def progress_hook(d):
            if d['status'] == 'downloading' and progress_callback:
                total = d.get('total_bytes') or d.get('total_bytes_estimate', 0)
                downloaded = d.get('downloaded_bytes', 0)
                if total > 0:
                    pct = int((downloaded / total) * 100)
                    progress_callback(min(pct, 95), f"Downloading: {pct}%")
            elif d['status'] == 'finished' and progress_callback:
                progress_callback(95, 'Download complete, processing...')

        ydl_opts = {
            'format': 'bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080][ext=mp4]/best',
            'outtmpl': output_path,
            'merge_output_format': 'mp4',
            'progress_hooks': [progress_hook],
            'quiet': True,
            'no_warnings': True,
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            actual_path = ydl.prepare_filename(info)

        # Ensure file exists
        if not os.path.exists(output_path):
            # Try to find the downloaded file
            for f in os.listdir(output_folder):
                if f.startswith(job_id):
                    actual = os.path.join(output_folder, f)
                    if actual != output_path:
                        os.rename(actual, output_path)
                    break

        if progress_callback:
            progress_callback(100, 'Download complete!')

        return output_path