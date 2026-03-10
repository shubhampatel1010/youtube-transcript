from fastapi import FastAPI, HTTPException
import re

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


# ─── HELPERS ─────────────────────────────────────────

def extract_video_id(url_or_id: str) -> str:

    if re.match(r'^[A-Za-z0-9_-]{11}$', url_or_id.strip()):
        return url_or_id.strip()

    match = re.search(r'youtu\.be/([A-Za-z0-9_-]{11})', url_or_id)
    if match:
        return match.group(1)

    match = re.search(r'[?&]v=([A-Za-z0-9_-]{11})', url_or_id)
    if match:
        return match.group(1)

    match = re.search(r'/shorts/([A-Za-z0-9_-]{11})', url_or_id)
    if match:
        return match.group(1)

    raise ValueError("Invalid YouTube URL or ID")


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

    try:

        api = YouTubeTranscriptApi()

        try:
            transcript_list = api.fetch(video_id, languages=["en"])
            result["language"] = "en"

        except Exception:

            transcripts = api.list(video_id)

            try:
                t = transcripts.find_generated_transcript(["en"])
            except Exception:
                t = next(iter(transcripts))

            transcript_list = t.fetch()
            result["language"] = t.language_code

        full_text = " ".join(
            seg.text.replace("\n", " ").strip()
            for seg in transcript_list
            if seg.text.strip()
        )

        result["success"] = True
        result["transcript"] = full_text
        result["segment_count"] = len(transcript_list)
        result["word_count"] = len(full_text.split())

    except TranscriptsDisabled:
        result["error"] = "Transcripts disabled"

    except VideoUnavailable:
        result["error"] = "Video unavailable"

    except NoTranscriptFound:
        result["error"] = "No transcript found"

    except Exception as e:
        result["error"] = str(e)

    return result


# ─── API ENDPOINT ────────────────────────────────────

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