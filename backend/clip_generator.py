# backend/clip_generator.py
import os
import subprocess
import json
from moviepy.editor import VideoFileClip, CompositeVideoClip, TextClip, ColorClip
import numpy as np


class ClipGenerator:
    def __init__(self, output_folder, temp_folder):
        self.output_folder = output_folder
        self.temp_folder = temp_folder

    def generate_clip(self, filepath, start_time, end_time, job_id, clip_index,
                      aspect_ratio='9:16', auto_reframe=True,
                      transcript_segments=None, add_subtitles=True,
                      subtitle_style='bold', virality_score=0):
        """Generate a single clip from the source video."""

        output_filename = f"{job_id}_clip_{clip_index}.mp4"
        output_path = os.path.join(self.output_folder, output_filename)
        thumbnail_filename = f"{job_id}_clip_{clip_index}_thumb.jpg"
        thumbnail_path = os.path.join(self.output_folder, thumbnail_filename)

        try:
            # Calculate target dimensions
            target_w, target_h = self._get_dimensions(aspect_ratio)

            # Use ffmpeg for better performance
            self._generate_clip_ffmpeg(
                filepath, output_path, start_time, end_time,
                target_w, target_h, auto_reframe,
                transcript_segments if add_subtitles else None,
                subtitle_style, job_id, clip_index
            )

            # Generate thumbnail
            self._generate_thumbnail(output_path, thumbnail_path)

            duration = end_time - start_time
            file_size = os.path.getsize(output_path) / (1024 * 1024)

            return {
                'index': clip_index,
                'filepath': output_path,
                'filename': output_filename,
                'thumbnail': thumbnail_filename,
                'start_time': start_time,
                'end_time': end_time,
                'duration': duration,
                'aspect_ratio': aspect_ratio,
                'virality_score': virality_score,
                'title': transcript_segments[0].get('text', '')[:50] if transcript_segments else f'Clip {clip_index + 1}',
                'file_size_mb': round(file_size, 2),
                'segments': transcript_segments or [],
                'preview_url': f'/api/clip/{job_id}/{clip_index}/preview',
                'download_url': f'/api/clip/{job_id}/{clip_index}/download',
                'thumbnail_url': f'/outputs/{thumbnail_filename}'
            }

        except Exception as e:
            print(f"Clip generation error: {e}")
            import traceback
            traceback.print_exc()
            # Try simpler approach
            return self._generate_clip_simple(
                filepath, output_path, start_time, end_time,
                job_id, clip_index, aspect_ratio, virality_score,
                transcript_segments
            )

    def _get_dimensions(self, aspect_ratio):
        """Get target dimensions for aspect ratio."""
        ratios = {
            '9:16': (1080, 1920),
            '1:1': (1080, 1080),
            '16:9': (1920, 1080),
            '4:5': (1080, 1350),
            '4:3': (1440, 1080),
        }
        return ratios.get(aspect_ratio, (1080, 1920))

    def _generate_clip_ffmpeg(self, input_path, output_path, start_time, end_time,
                               target_w, target_h, auto_reframe,
                               segments, subtitle_style, job_id, clip_index):
        """Generate clip using ffmpeg for better performance."""

        duration = end_time - start_time

        # Build filter complex
        filters = []

        if auto_reframe and target_w < target_h:
            # Portrait mode: crop center of video
            filters.append(
                f"crop=ih*{target_w}/{target_h}:ih:(iw-ih*{target_w}/{target_h})/2:0,"
                f"scale={target_w}:{target_h}"
            )
        else:
            # Scale and pad
            filters.append(
                f"scale={target_w}:{target_h}:force_original_aspect_ratio=decrease,"
                f"pad={target_w}:{target_h}:(ow-iw)/2:(oh-ih)/2:black"
            )

        # Add subtitles if segments exist
        subtitle_file = None
        if segments and len(segments) > 0:
            from subtitle_generator import SubtitleGenerator
            sub_gen = SubtitleGenerator()

            subtitle_file = os.path.join(
                self.temp_folder, f"{job_id}_clip_{clip_index}.ass"
            )
            ass_content = sub_gen.generate_ass(
                segments, subtitle_style, target_w, target_h
            )
            with open(subtitle_file, 'w', encoding='utf-8') as f:
                f.write(ass_content)

            # Escape file path for ffmpeg filter
            escaped_path = subtitle_file.replace('\\', '/').replace(':', '\\:')
            filters.append(f"ass='{escaped_path}'")

        filter_str = ','.join(filters)

        cmd = [
            'ffmpeg', '-y',
            '-ss', str(start_time),
            '-t', str(duration),
            '-i', input_path,
            '-vf', filter_str,
            '-c:v', 'libx264',
            '-preset', 'fast',
            '-crf', '23',
            '-c:a', 'aac',
            '-b:a', '128k',
            '-ar', '44100',
            '-movflags', '+faststart',
            '-max_muxing_queue_size', '1024',
            output_path
        ]

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            if result.returncode != 0:
                print(f"FFmpeg error: {result.stderr[:500]}")
                # Try without subtitles
                if subtitle_file:
                    simple_filter = filters[0]  # Just the scaling filter
                    cmd_simple = [
                        'ffmpeg', '-y',
                        '-ss', str(start_time),
                        '-t', str(duration),
                        '-i', input_path,
                        '-vf', simple_filter,
                        '-c:v', 'libx264',
                        '-preset', 'fast',
                        '-crf', '23',
                        '-c:a', 'aac',
                        '-b:a', '128k',
                        '-movflags', '+faststart',
                        output_path
                    ]
                    subprocess.run(cmd_simple, capture_output=True, text=True, timeout=300)
        except subprocess.TimeoutExpired:
            print("FFmpeg timed out, trying simple cut...")
            self._simple_cut(input_path, output_path, start_time, duration)

    def _simple_cut(self, input_path, output_path, start_time, duration):
        """Simple video cut without filters."""
        cmd = [
            'ffmpeg', '-y',
            '-ss', str(start_time),
            '-t', str(duration),
            '-i', input_path,
            '-c', 'copy',
            '-movflags', '+faststart',
            output_path
        ]
        subprocess.run(cmd, capture_output=True, text=True, timeout=120)

    def _generate_clip_simple(self, filepath, output_path, start_time, end_time,
                               job_id, clip_index, aspect_ratio, virality_score,
                               segments):
        """Simple fallback clip generation."""
        try:
            self._simple_cut(filepath, output_path, start_time, end_time - start_time)

            thumbnail_filename = f"{job_id}_clip_{clip_index}_thumb.jpg"
            thumbnail_path = os.path.join(self.output_folder, thumbnail_filename)
            self._generate_thumbnail(output_path, thumbnail_path)

            return {
                'index': clip_index,
                'filepath': output_path,
                'filename': os.path.basename(output_path),
                'thumbnail': thumbnail_filename,
                'start_time': start_time,
                'end_time': end_time,
                'duration': end_time - start_time,
                'aspect_ratio': aspect_ratio,
                'virality_score': virality_score,
                'title': f'Clip {clip_index + 1}',
                'file_size_mb': round(os.path.getsize(output_path) / (1024 * 1024), 2) if os.path.exists(output_path) else 0,
                'segments': segments or [],
                'preview_url': f'/api/clip/{job_id}/{clip_index}/preview',
                'download_url': f'/api/clip/{job_id}/{clip_index}/download',
                'thumbnail_url': f'/outputs/{thumbnail_filename}'
            }
        except Exception as e:
            print(f"Simple clip generation also failed: {e}")
            return {
                'index': clip_index,
                'filepath': '',
                'filename': '',
                'thumbnail': '',
                'start_time': start_time,
                'end_time': end_time,
                'duration': end_time - start_time,
                'aspect_ratio': aspect_ratio,
                'virality_score': virality_score,
                'title': f'Clip {clip_index + 1} (failed)',
                'file_size_mb': 0,
                'segments': segments or [],
                'error': str(e)
            }

    def _generate_thumbnail(self, video_path, thumbnail_path):
        """Generate thumbnail from video."""
        try:
            cmd = [
                'ffmpeg', '-y',
                '-i', video_path,
                '-ss', '1',
                '-vframes', '1',
                '-q:v', '3',
                thumbnail_path
            ]
            subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        except Exception as e:
            print(f"Thumbnail generation failed: {e}")