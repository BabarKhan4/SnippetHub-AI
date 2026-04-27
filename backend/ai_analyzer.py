# backend/ai_analyzer.py
import json
import requests
import re


class AIAnalyzer:
    def __init__(self):
        self.ollama_base_url = "http://localhost:11434"
        self.model_name = "llama3.1:8b"

    def check_ollama_connection(self):
        """Check if Ollama is running and accessible."""
        try:
            response = requests.get(f"{self.ollama_base_url}/api/tags", timeout=5)
            return response.status_code == 200
        except:
            return False

    def get_available_models(self):
        """Get list of available Ollama models."""
        try:
            response = requests.get(f"{self.ollama_base_url}/api/tags", timeout=5)
            if response.status_code == 200:
                data = response.json()
                return [model['name'] for model in data.get('models', [])]
        except:
            pass
        return []

    def query_ollama(self, prompt, system_prompt=""):
        """Send a query to Ollama and get response."""
        try:
            payload = {
                "model": self.model_name,
                "prompt": prompt,
                "system": system_prompt,
                "stream": False,
                "options": {
                    "temperature": 0.3,
                    "num_predict": 4096
                }
            }
            response = requests.post(
                f"{self.ollama_base_url}/api/generate",
                json=payload,
                timeout=120
            )
            if response.status_code == 200:
                return response.json().get('response', '')
            else:
                print(f"Ollama error: {response.status_code} {response.text}")
                return None
        except Exception as e:
            print(f"Ollama query failed: {e}")
            return None

    def find_viral_moments(self, transcript, scenes, video_info, 
                           min_duration=15, max_duration=60, num_clips=10):
        """Use AI to identify the most viral-worthy moments in the video."""

        # Build transcript text with timestamps
        transcript_text = ""
        for seg in transcript.get('segments', []):
            start = seg.get('start', 0)
            end = seg.get('end', 0)
            text = seg.get('text', '').strip()
            if text:
                transcript_text += f"[{self._format_time(start)} - {self._format_time(end)}] {text}\n"

        if not transcript_text.strip():
            # Fallback: generate evenly spaced clips
            return self._generate_fallback_clips(
                video_info.get('duration', 60), min_duration, max_duration, num_clips
            )

        # Truncate transcript if too long
        if len(transcript_text) > 8000:
            transcript_text = transcript_text[:8000] + "\n... [truncated]"

        system_prompt = """You are an expert social media content strategist specializing in creating viral short-form videos. 
Your job is to analyze video transcripts and identify the most engaging, viral-worthy moments that would perform well as YouTube Shorts, TikToks, or Instagram Reels.

Look for:
1. Emotional peaks - moments of surprise, humor, drama, or inspiration
2. Key insights or revelations
3. Controversial or debate-worthy statements
4. Quotable moments
5. Story climaxes or punchlines
6. Strong hooks that grab attention in the first 3 seconds
7. Complete thoughts that work as standalone clips

You MUST respond with ONLY valid JSON, no other text."""

        prompt = f"""Analyze this video transcript and identify the top {num_clips} most viral-worthy moments for short-form video clips.

Video Duration: {video_info.get('duration', 0):.1f} seconds
Each clip should be between {min_duration} and {max_duration} seconds.

TRANSCRIPT:
{transcript_text}

Respond with ONLY a JSON array. Each object must have these exact fields:
- "start_time": start time in seconds (number)
- "end_time": end time in seconds (number)
- "title": catchy title for the clip (string)
- "description": why this moment is viral-worthy (string)
- "virality_score": estimated virality score from 0-100 (number)
- "hook": the first sentence/hook of the clip (string)
- "tags": relevant hashtags as array of strings

Example format:
[
  {{
    "start_time": 45.0,
    "end_time": 85.0,
    "title": "Mind-Blowing Revelation",
    "description": "Speaker reveals surprising statistic",
    "virality_score": 85,
    "hook": "Did you know that...",
    "tags": ["#mindblown", "#facts"]
  }}
]

Return ONLY the JSON array:"""

        response = self.query_ollama(prompt, system_prompt)

        if response:
            clips = self._parse_clips_response(response, transcript, 
                                                min_duration, max_duration,
                                                video_info.get('duration', 0))
            if clips:
                # Enrich clips with transcript segments
                for clip in clips:
                    clip['segments'] = self._get_segments_for_range(
                        transcript, clip['start_time'], clip['end_time']
                    )
                return clips[:num_clips]

        # Fallback to heuristic-based clip detection
        print("AI analysis failed, using heuristic fallback...")
        return self._heuristic_clip_detection(
            transcript, scenes, video_info, min_duration, max_duration, num_clips
        )

    def _parse_clips_response(self, response, transcript, min_dur, max_dur, total_duration):
        """Parse the AI response into clip data."""
        try:
            # Try to extract JSON from response
            json_match = re.search(r'\[[\s\S]*\]', response)
            if json_match:
                clips = json.loads(json_match.group())
            else:
                clips = json.loads(response)

            valid_clips = []
            for clip in clips:
                start = float(clip.get('start_time', 0))
                end = float(clip.get('end_time', 0))
                duration = end - start

                # Validate
                if start < 0:
                    start = 0
                if end > total_duration:
                    end = total_duration
                if duration < min_dur:
                    end = min(start + min_dur, total_duration)
                if duration > max_dur:
                    end = start + max_dur

                if end > start and (end - start) >= min_dur * 0.8:
                    valid_clips.append({
                        'start_time': start,
                        'end_time': end,
                        'duration': end - start,
                        'title': clip.get('title', f'Clip {len(valid_clips) + 1}'),
                        'description': clip.get('description', ''),
                        'virality_score': min(100, max(0, int(clip.get('virality_score', 50)))),
                        'hook': clip.get('hook', ''),
                        'tags': clip.get('tags', []),
                        'segments': []
                    })

            # Sort by virality score
            valid_clips.sort(key=lambda x: x['virality_score'], reverse=True)
            return valid_clips

        except (json.JSONDecodeError, ValueError) as e:
            print(f"Failed to parse AI response: {e}")
            print(f"Response was: {response[:500]}")
            return None

    def _get_segments_for_range(self, transcript, start_time, end_time):
        """Get transcript segments that fall within a time range."""
        segments = []
        for seg in transcript.get('segments', []):
            seg_start = seg.get('start', 0)
            seg_end = seg.get('end', 0)
            if seg_start >= start_time and seg_end <= end_time:
                segments.append({
                    'start': seg_start - start_time,
                    'end': seg_end - start_time,
                    'text': seg.get('text', '').strip(),
                    'words': seg.get('words', [])
                })
            elif seg_start < end_time and seg_end > start_time:
                # Partial overlap
                segments.append({
                    'start': max(0, seg_start - start_time),
                    'end': min(end_time - start_time, seg_end - start_time),
                    'text': seg.get('text', '').strip(),
                    'words': seg.get('words', [])
                })
        return segments

    def _heuristic_clip_detection(self, transcript, scenes, video_info, 
                                   min_duration, max_duration, num_clips):
        """Fallback heuristic-based clip detection when AI is unavailable."""
        clips = []
        segments = transcript.get('segments', [])
        duration = video_info.get('duration', 60)

        if not segments:
            return self._generate_fallback_clips(duration, min_duration, max_duration, num_clips)

        # Score segments based on various heuristics
        scored_windows = []
        window_step = 5  # seconds

        for start in range(0, int(duration) - min_duration, window_step):
            end = min(start + max_duration, duration)
            window_segments = [s for s in segments 
                             if s.get('start', 0) >= start and s.get('end', 0) <= end]

            if not window_segments:
                continue

            # Calculate score
            score = 0
            text = ' '.join([s.get('text', '') for s in window_segments])

            # Length score (prefer clips with more content)
            score += min(len(text.split()), 50) * 2

            # Engagement keywords
            engagement_words = [
                'amazing', 'incredible', 'secret', 'never', 'always',
                'important', 'mistake', 'truth', 'believe', 'shocking',
                'reveal', 'actually', 'problem', 'solution', 'how to',
                'why', 'best', 'worst', 'first', 'last', 'stop',
                'start', 'must', 'need', 'hack', 'tip', 'trick'
            ]
            for word in engagement_words:
                if word.lower() in text.lower():
                    score += 10

            # Question marks and exclamation marks
            score += text.count('?') * 5
            score += text.count('!') * 5

            # Sentence completeness
            if text.strip().endswith(('.', '!', '?')):
                score += 10

            scored_windows.append({
                'start_time': float(start),
                'end_time': float(end),
                'duration': end - start,
                'score': score,
                'text': text[:100],
                'segments': [{
                    'start': s['start'] - start,
                    'end': s['end'] - start,
                    'text': s.get('text', ''),
                    'words': s.get('words', [])
                } for s in window_segments]
            })

        # Sort by score and remove overlapping clips
        scored_windows.sort(key=lambda x: x['score'], reverse=True)
        selected = []
        for window in scored_windows:
            overlap = False
            for sel in selected:
                if (window['start_time'] < sel['end_time'] and 
                    window['end_time'] > sel['start_time']):
                    overlap = True
                    break
            if not overlap:
                selected.append({
                    **window,
                    'title': f"Highlight {len(selected) + 1}",
                    'description': window['text'][:100],
                    'virality_score': min(100, window['score']),
                    'hook': window['text'][:50],
                    'tags': ['#shorts', '#highlights']
                })
            if len(selected) >= num_clips:
                break

        return selected if selected else self._generate_fallback_clips(
            duration, min_duration, max_duration, num_clips
        )

    def _generate_fallback_clips(self, duration, min_duration, max_duration, num_clips):
        """Generate evenly spaced clips as ultimate fallback."""
        clips = []
        clip_duration = min(max_duration, max(min_duration, duration / num_clips))
        step = duration / num_clips

        for i in range(min(num_clips, int(duration / min_duration))):
            start = i * step
            end = min(start + clip_duration, duration)
            if end - start < min_duration * 0.5:
                continue
            clips.append({
                'start_time': start,
                'end_time': end,
                'duration': end - start,
                'title': f'Clip {i + 1}',
                'description': f'Auto-generated clip from {self._format_time(start)} to {self._format_time(end)}',
                'virality_score': max(10, 50 - i * 5),
                'hook': '',
                'tags': ['#shorts'],
                'segments': []
            })
        return clips

    def _format_time(self, seconds):
        """Format seconds into MM:SS."""
        m = int(seconds // 60)
        s = int(seconds % 60)
        return f"{m:02d}:{s:02d}"