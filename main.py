from fastapi import FastAPI, HTTPException
import re
import requests

from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    TranscriptsDisabled,
    NoTranscriptFound,
    VideoUnavailable
)

app = FastAPI(
    title="YouTube Transcript API",
    description="Fetch transcripts from YouTube videos",
    version="1.0"
)

# ─────────────────────────────
# PROXY LIST (fallback system)
# ─────────────────────────────

PROXIES = [
    None,  # first try without proxy
    {"http": "http://38.54.71.67:80", "https": "http://38.54.71.67:80"},
    {"http": "http://51.158.68.68:8811", "https": "http://51.158.68.68:8811"},
    {"http": "http://103.152.112.145:80", "https": "http://103.152.112.145:80"},
]

# ─────────────────────────────
# EXTRACT VIDEO ID
# ─────────────────────────────

def extract_video_id(url_or_id: str) -> str:

    url_or_id = url_or_id.strip()

    if re.match(r'^[A-Za-z0-9_-]{11}$', url_or_id):
        return url_or_id

    patterns = [
        r'youtu\.be/([A-Za-z0-9_-]{11})',
        r'[?&]v=([A-Za-z0-9_-]{11})',
        r'/shorts/([A-Za-z0-9_-]{11})'
    ]

    for pattern in patterns:
        match = re.search(pattern, url_or_id)
        if match:
            return match.group(1)

    raise ValueError("Invalid YouTube URL or ID")

# ─────────────────────────────
# GET TRANSCRIPT WITH PROXY
# ─────────────────────────────

def get_transcript(video_id: str):

    result = {
        "video_id": video_id,
        "video_url": f"https://www.youtube.com/watch?v={video_id}",
        "success": False,
        "transcript": "",
        "language": "",
        "segment_count": 0,
        "word_count": 0,
        "error": None
    }

    for proxy in PROXIES:

        try:

            session = requests.Session()

            if proxy:
                session.proxies.update(proxy)

            api = YouTubeTranscriptApi(http_client=session)

            try:
                transcript_list = api.fetch(video_id, languages=["en"])
                language = "en"

            except Exception:

                transcripts = api.list(video_id)

                try:
                    t = transcripts.find_generated_transcript(["en"])
                except Exception:
                    t = next(iter(transcripts))

                transcript_list = t.fetch()
                language = t.language_code

            full_text = " ".join(
                seg.text.replace("\n", " ").strip()
                for seg in transcript_list
                if seg.text.strip()
            )

            result["success"] = True
            result["transcript"] = full_text
            result["language"] = language
            result["segment_count"] = len(transcript_list)
            result["word_count"] = len(full_text.split())

            return result

        except TranscriptsDisabled:
            result["error"] = "Transcripts disabled"
            return result

        except VideoUnavailable:
            result["error"] = "Video unavailable"
            return result

        except NoTranscriptFound:
            result["error"] = "No transcript found"
            return result

        except Exception as e:
            result["error"] = str(e)
            continue

    return result

# ─────────────────────────────
# HEALTH CHECK
# ─────────────────────────────

@app.get("/")
def home():
    return {"status": "API Running"}

# ─────────────────────────────
# TRANSCRIPT API
# ─────────────────────────────

@app.get("/transcript")
def transcript(video: str):

    try:

        video_id = extract_video_id(video)

        result = get_transcript(video_id)

        if not result["success"]:
            raise HTTPException(status_code=400, detail=result["error"])

        return result

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))