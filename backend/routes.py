from fastapi import APIRouter, UploadFile, File, Form
import os, uuid, shutil
from backend.ffmpeg_utils import (
    trim_video, merge_videos, mute_unmute_video, 
    trim_audio_to_wav, merge_wav_audios, final_merge_mix,      # New name
    final_merge_replace
)

router = APIRouter()

# Paths
VIDEO_IN = "media/videos/input"
VIDEO_CLIPS = "media/videos/clips"
VIDEO_OUT = "media/videos/output"
AUDIO_IN = "media/audio/input"
AUDIO_CLIPS = "media/audio/clips"
AUDIO_OUT = "media/audio/output"
FINAL_OUT = "media/output"

# Step 1: Video Preview & Save
@router.post("/video/preview")
async def video_preview(
    videos: list[UploadFile] = File(...),
    starts: list[float] = Form(...),
    ends: list[float] = Form(...)
):
    clips = []
    for i, v in enumerate(videos):
        vid = uuid.uuid4().hex
        in_path = f"{VIDEO_IN}/{vid}_{v.filename}"
        clip_path = f"{VIDEO_CLIPS}/{vid}.mp4"
        with open(in_path, "wb") as f:
            shutil.copyfileobj(v.file, f)
        trim_video(in_path, starts[i], ends[i], clip_path)
        clips.append(clip_path)
    
    preview_path = f"{VIDEO_OUT}/preview_video.mp4"
    merge_videos(clips, preview_path)
    
    # Initialize the 'processed' version as an exact copy (unmuted by default)
    shutil.copy(preview_path, f"{VIDEO_OUT}/processed_video.mp4")
    
    return {"video": "/media/videos/output/processed_video.mp4"}

@router.post("/video/confirm")
def video_confirm():
    # Generate unique ID for this saved version
    unique_id = uuid.uuid4().hex
    filename = f"merged_{unique_id}.mp4"
    save_path = f"{VIDEO_OUT}/{filename}"
    
    # Copy the preview to the unique filename
    shutil.copy(f"{VIDEO_OUT}/preview_video.mp4", save_path)
    
    # We also keep a 'processed_video.mp4' as the pointer for Step 4
    shutil.copy(save_path, f"{VIDEO_OUT}/processed_video.mp4")
    
    return {"status": "saved", "filename": filename}

# Step 2: Mute/Unmute
@router.post("/video/audio-toggle")
def toggle_audio(mute: bool = Form(...)):
    # MASTER SOURCE: Always contains the original audio from Step 1
    master_path = f"{VIDEO_OUT}/preview_video.mp4"
    
    # OUTPUT: This is what the user sees and what Step 4 will use
    out_path = f"{VIDEO_OUT}/processed_video.mp4"
    
    if not os.path.exists(master_path):
        return {"error": "Please merge videos first!"}, 400

    if mute:
        # Generate a version with NO audio from the master
        mute_unmute_video(master_path, out_path, mute=True)
    else:
        # Generate a version WITH audio by copying the master exactly
        # This effectively "unmutes" by restoring the original sound
        shutil.copy(master_path, out_path)
        
    return {"video": "/media/videos/output/processed_video.mp4"}

# Step 3: Audio Preview & Save
@router.post("/audio/preview")
async def audio_preview(
    audios: list[UploadFile] = File(...),
    starts: list[float] = Form(...),
    ends: list[float] = Form(...)
):
    clips = []
    for i, a in enumerate(audios):
        aid = uuid.uuid4().hex
        in_path = f"{AUDIO_IN}/{aid}_{a.filename}"
        clip_path = f"{AUDIO_CLIPS}/{aid}.wav"
        with open(in_path, "wb") as f:
            shutil.copyfileobj(a.file, f)
        trim_audio_to_wav(in_path, starts[i], ends[i], clip_path)
        clips.append(clip_path)
    
    preview_path = f"{AUDIO_OUT}/preview_audio.aac"
    merge_wav_audios(clips, preview_path)
    return {"audio": "/media/audio/output/preview_audio.aac"}

@router.post("/audio/confirm")
def audio_confirm():
    unique_id = uuid.uuid4().hex
    filename = f"merged_{unique_id}.aac"
    save_path = f"{AUDIO_OUT}/{filename}"
    
    shutil.copy(f"{AUDIO_OUT}/preview_audio.aac", save_path)
    
    # Pointer for the final merge step
    shutil.copy(save_path, f"{AUDIO_OUT}/merged_audio.aac")
    
    return {"status": "saved", "filename": filename}

# Step 4: Final
@router.post("/final/merge")
def final_process(muted: bool = False): 
    # Check your terminal logs! 
    # If it says 'False' while you wanted 'Muted', the JS is the problem.
    print(f"--- Processing Final Merge | Muted State: {muted} ---")
    
    unique_id = uuid.uuid4().hex
    filename = f"final_{unique_id}.mp4"
    out = f"{FINAL_OUT}/{filename}"
    
    # preview_video.mp4 is our MASTER with original sound
    video_source = f"{VIDEO_OUT}/preview_video.mp4" 
    audio_source = f"{AUDIO_OUT}/merged_audio.aac"
    
    if muted:
        # User wants NO original voice, only the background music
        final_merge_replace(video_source, audio_source, out)
    else:
        # User wants BOTH original voice and background music mixed
        final_merge_mix(video_source, audio_source, out)
    
    return {"video": f"/media/output/{filename}"}

@router.post("/video/trim-single")
async def trim_single_video(
    video: UploadFile = File(...),
    start: float = Form(...),
    end: float = Form(...)
):
    tid = uuid.uuid4().hex
    in_path = f"{VIDEO_IN}/{tid}_raw.mp4"
    out_path = f"{VIDEO_CLIPS}/{tid}_trimmed.mp4"
    
    with open(in_path, "wb") as f:
        shutil.copyfileobj(video.file, f)
        
    trim_video(in_path, start, end, out_path)
    return {"clip_url": f"/media/videos/clips/{tid}_trimmed.mp4"}

@router.post("/audio/trim-single")
async def trim_single_audio(
    audio: UploadFile = File(...),
    start: float = Form(...),
    end: float = Form(...)
):
    tid = uuid.uuid4().hex
    # Support both uploaded files and recorded blobs (usually webm/ogg)
    in_path = f"{AUDIO_IN}/{tid}_raw_audio" 
    out_path = f"{AUDIO_CLIPS}/{tid}_trimmed.wav"
    
    with open(in_path, "wb") as f:
        shutil.copyfileobj(audio.file, f)
        
    trim_audio_to_wav(in_path, start, end, out_path)
    return {"clip_url": f"/media/audio/clips/{tid}_trimmed.wav"}