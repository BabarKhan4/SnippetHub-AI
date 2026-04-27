# backend/subtitle_generator.py
import os
import json


class SubtitleGenerator:
    def __init__(self):
        self.model = None
        self.model_size = "base"

    def _load_model(self):
        """Lazy load whisper model."""
        if self.model is None:
            try:
                import whisper
                print(f"Loading Whisper model ({self.model_size})...")
                self.model = whisper.load_model(self.model_size)
                print("Whisper model loaded successfully!")
            except Exception as e:
                print(f"Failed to load Whisper: {e}")
                self.model = None

    def transcribe(self, audio_path):
        """Transcribe audio file using Whisper."""
        self._load_model()

        if self.model is None:
            print("Whisper not available, returning empty transcript")
            return {'segments': [], 'text': '', 'language': 'en'}

        try:
            result = self.model.transcribe(
                audio_path,
                word_timestamps=True,
                verbose=False
            )

            segments = []
            for seg in result.get('segments', []):
                words = []
                for word_data in seg.get('words', []):
                    words.append({
                        'word': word_data.get('word', ''),
                        'start': word_data.get('start', 0),
                        'end': word_data.get('end', 0),
                        'probability': word_data.get('probability', 0)
                    })

                segments.append({
                    'start': seg.get('start', 0),
                    'end': seg.get('end', 0),
                    'text': seg.get('text', '').strip(),
                    'words': words
                })

            return {
                'segments': segments,
                'text': result.get('text', ''),
                'language': result.get('language', 'en')
            }
        except Exception as e:
            print(f"Transcription failed: {e}")
            return {'segments': [], 'text': '', 'language': 'en'}

    def generate_srt(self, segments, offset=0):
        """Generate SRT subtitle content from segments."""
        srt_content = ""
        counter = 1

        for seg in segments:
            start = seg.get('start', 0) + offset
            end = seg.get('end', 0) + offset
            text = seg.get('text', '').strip()

            if not text:
                continue

            # Split long segments into smaller chunks
            words = text.split()
            chunk_size = 8  # words per subtitle line
            
            if len(words) <= chunk_size:
                srt_content += f"{counter}\n"
                srt_content += f"{self._srt_time(start)} --> {self._srt_time(end)}\n"
                srt_content += f"{text}\n\n"
                counter += 1
            else:
                # Split into chunks
                word_data = seg.get('words', [])
                for i in range(0, len(words), chunk_size):
                    chunk_words = words[i:i + chunk_size]
                    chunk_text = ' '.join(chunk_words)

                    if word_data and i < len(word_data):
                        chunk_start = word_data[min(i, len(word_data) - 1)].get('start', start)
                        end_idx = min(i + chunk_size - 1, len(word_data) - 1)
                        chunk_end = word_data[end_idx].get('end', end)
                    else:
                        total_duration = end - start
                        chunk_start = start + (i / len(words)) * total_duration
                        chunk_end = start + (min(i + chunk_size, len(words)) / len(words)) * total_duration

                    srt_content += f"{counter}\n"
                    srt_content += f"{self._srt_time(chunk_start)} --> {self._srt_time(chunk_end)}\n"
                    srt_content += f"{chunk_text}\n\n"
                    counter += 1

        return srt_content

    def generate_ass(self, segments, style='bold', video_width=1080, video_height=1920):
        """Generate ASS subtitle file for styled subtitles."""
        styles = {
            'bold': {
                'fontname': 'Arial',
                'fontsize': 52,
                'primary_color': '&H00FFFFFF',
                'outline_color': '&H00000000',
                'back_color': '&H80000000',
                'bold': -1,
                'outline': 3,
                'shadow': 2,
                'alignment': 2,
                'margin_v': 120
            },
            'minimal': {
                'fontname': 'Helvetica',
                'fontsize': 42,
                'primary_color': '&H00FFFFFF',
                'outline_color': '&H00000000',
                'back_color': '&H00000000',
                'bold': 0,
                'outline': 2,
                'shadow': 0,
                'alignment': 2,
                'margin_v': 100
            },
            'karaoke': {
                'fontname': 'Impact',
                'fontsize': 58,
                'primary_color': '&H0000FFFF',
                'outline_color': '&H00000000',
                'back_color': '&H00000000',
                'bold': -1,
                'outline': 4,
                'shadow': 2,
                'alignment': 2,
                'margin_v': 140
            },
            'boxed': {
                'fontname': 'Arial',
                'fontsize': 46,
                'primary_color': '&H00FFFFFF',
                'outline_color': '&H00000000',
                'back_color': '&HC8000000',
                'bold': -1,
                'outline': 0,
                'shadow': 0,
                'alignment': 2,
                'margin_v': 110,
                'border_style': 3
            }
        }

        s = styles.get(style, styles['bold'])
        border_style = s.get('border_style', 1)

        ass_content = f"""[Script Info]
Title: Subtitles
ScriptType: v4.00+
PlayResX: {video_width}
PlayResY: {video_height}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{s['fontname']},{s['fontsize']},{s['primary_color']},&H000000FF,{s['outline_color']},{s['back_color']},{s['bold']},0,0,0,100,100,0,0,{border_style},{s['outline']},{s['shadow']},{s['alignment']},40,40,{s['margin_v']},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

        for seg in segments:
            start = seg.get('start', 0)
            end = seg.get('end', 0)
            text = seg.get('text', '').strip()

            if not text:
                continue

            words = text.split()
            chunk_size = 6

            word_data = seg.get('words', [])
            for i in range(0, len(words), chunk_size):
                chunk_words = words[i:i + chunk_size]
                chunk_text = ' '.join(chunk_words)

                if word_data and i < len(word_data):
                    chunk_start = word_data[min(i, len(word_data) - 1)].get('start', start)
                    end_idx = min(i + chunk_size - 1, len(word_data) - 1)
                    chunk_end = word_data[end_idx].get('end', end)
                else:
                    total_duration = end - start
                    chunk_start = start + (i / max(len(words), 1)) * total_duration
                    chunk_end = start + (min(i + chunk_size, len(words)) / max(len(words), 1)) * total_duration

                start_str = self._ass_time(chunk_start)
                end_str = self._ass_time(chunk_end)

                # Add word-level highlighting for karaoke style
                if style == 'karaoke' and word_data:
                    highlighted_text = self._create_karaoke_text(
                        chunk_words, word_data, i, chunk_start
                    )
                    ass_content += f"Dialogue: 0,{start_str},{end_str},Default,,0,0,0,,{highlighted_text}\n"
                else:
                    ass_content += f"Dialogue: 0,{start_str},{end_str},Default,,0,0,0,,{chunk_text}\n"

        return ass_content

    def _create_karaoke_text(self, words, word_data, word_offset, base_start):
        """Create karaoke-style highlighted text."""
        parts = []
        for j, word in enumerate(words):
            idx = word_offset + j
            if idx < len(word_data):
                word_dur = int((word_data[idx].get('end', 0) - word_data[idx].get('start', 0)) * 100)
                parts.append(f"{{\\kf{word_dur}}}{word}")
            else:
                parts.append(word)
        return ' '.join(parts)

    def _srt_time(self, seconds):
        """Convert seconds to SRT time format."""
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        ms = int((seconds % 1) * 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    def _ass_time(self, seconds):
        """Convert seconds to ASS time format."""
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        cs = int((seconds % 1) * 100)
        return f"{h}:{m:02d}:{s:02d}.{cs:02d}"