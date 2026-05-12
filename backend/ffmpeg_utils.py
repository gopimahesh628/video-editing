import subprocess
import os

def trim_video(in_path, start, end, out_path):
    duration = end - start
    cmd = [
        'ffmpeg', '-y', 
        '-ss', str(start), 
        '-t', str(duration),
        '-i', in_path, 
        '-c:v', 'libx264', 
        '-c:a', 'aac', 
        '-r', '30',           # Force 30 Frames Per Second
        '-ar', '44100',       # Force 44.1kHz Audio
        '-movflags', '+faststart', 
        out_path
    ]
    subprocess.run(cmd, check=True)
    
def merge_videos(video_list, output_path):
    inputs = []
    filter_complex = ""
    
    for i, vid in enumerate(video_list):
        inputs.extend(['-i', os.path.abspath(vid)])
        # This filter forces the video to 1280x720 while keeping aspect ratio 
        # (adds black bars if necessary)
        filter_complex += (
            f"[{i}:v]scale=1280:720:force_original_aspect_ratio=decrease,"
            f"pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1[v{i}];"
        )

    # Now we concat the processed streams [v0][0:a][v1][1:a]...
    n = len(video_list)
    concat_inputs = "".join([f"[v{i}][{i}:a]" for i in range(n)])
    filter_complex += f"{concat_inputs}concat=n={n}:v=1:a=1[v][a]"
    
    cmd = [
        'ffmpeg', '-y'
    ] + inputs + [
        '-filter_complex', filter_complex,
        '-map', '[v]', '-map', '[a]',
        '-c:v', 'libx264', '-preset', 'veryfast', 
        '-pix_fmt', 'yuv420p',
        '-c:a', 'aac', '-b:a', '192k',
        # Fixed the deprecated -vsync warning from your log
        '-fps_mode', 'vfr', 
        output_path
    ]
    
    subprocess.run(cmd, check=True)
    
def mute_unmute_video(in_path, out_path, mute=True):
    if mute:
        cmd = ['ffmpeg', '-y', '-i', in_path, '-an', '-vcodec', 'copy', out_path]
    else:
        cmd = ['ffmpeg', '-y', '-i', in_path, '-vcodec', 'copy', '-acodec', 'copy', out_path]
    subprocess.run(cmd, check=True)

def trim_audio_to_wav(in_path, start, end, out_path):
    duration = end - start
    # We add '-vn' to ignore any video streams (in case they upload an mp4 as audio)
    # We use 'pcm_s16le' to force a standard WAV format for easy merging
    cmd = [
        'ffmpeg', '-y', '-ss', str(start), '-t', str(duration),
        '-i', in_path, '-vn', '-acodec', 'pcm_s16le', '-ar', '44100', '-ac', '2', out_path
    ]
    subprocess.run(cmd, check=True)

def merge_wav_audios(audio_list, output_path):
    list_file = "inputs_aud.txt"
    with open(list_file, "w") as f:
        for aud in audio_list:
            f.write(f"file '{os.path.abspath(aud)}'\n")
    
    # Since they are all now standard WAVs from the previous step, 
    # the concat will be perfectly smooth.
    cmd = [
        'ffmpeg', '-y', '-f', 'concat', '-safe', '0',
        '-i', list_file, '-c:a', 'aac', '-b:a', '192k', output_path
    ]
    subprocess.run(cmd, check=True)
    if os.path.exists(list_file): os.remove(list_file)

# Function for MIXING (Original Voice + Background Music)
def final_merge_replace(video_in, audio_in, output_path):
    # This function strictly takes Video from Input 0 and Audio from Input 1
    cmd = [
        'ffmpeg', '-y',
        '-i', os.path.abspath(video_in),
        '-i', os.path.abspath(audio_in),
        '-map', '0:v:0',    # Take Video from source 1
        '-map', '1:a:0',    # Take Audio ONLY from source 2
        '-c:v', 'copy',     # Keep original video quality
        '-c:a', 'aac',      # Encode background audio
        '-shortest', 
        output_path
    ]
    subprocess.run(cmd, check=True)

def final_merge_mix(video_in, audio_in, output_path):
    # This function mixes the voices from Input 0 with the music from Input 1
    cmd = [
        'ffmpeg', '-y',
        '-i', os.path.abspath(video_in),
        '-i', os.path.abspath(audio_in),
        '-filter_complex', 
        "[0:a]volume=1.0[main];[1:a]volume=0.5[bg];[main][bg]amix=inputs=2:duration=first[a]",
        '-map', '0:v:0',    # Use original video
        '-map', '[a]',      # Use the mixed audio track
        '-c:v', 'copy', 
        '-c:a', 'aac',
        '-shortest',
        output_path
    ]
    subprocess.run(cmd, check=True)