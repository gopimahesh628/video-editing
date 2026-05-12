const API_URL = "http://localhost:8000";
let mediaRecorder;
let audioChunks = [];
let isVideoMuted = false;

// --- HELPERS FOR ROWS ---
function addVideoRow() {
    const id = Date.now();
    const html = `
        <div class="row" id="v-row-${id}">
            <input type="file" class="v-file" accept="video/*">
            Start: <input type="number" class="v-start" value="0">
            End: <input type="number" class="v-end" value="5">
            <button class="ok-btn" onclick="trimSingleVideo('${id}')">Trim & OK</button>
        </div>`;
    document.getElementById('videoContainer').insertAdjacentHTML('beforeend', html);
}

function addAudioRow() {
    const id = Date.now();
    const html = `
        <div class="row a-row" id="a-row-${id}">
            <input type="file" class="a-file" accept="audio/*, .mp3, .wav, .mpeg, .m4a, .ogg, .webm">
            
            <span>OR</span>
            
            <button class="rec-btn" id="rec-${id}" onclick="startRecording('${id}')">🎤 Record</button>
            <button class="stop-btn hidden" id="stop-${id}" onclick="stopRecording('${id}')">⏹ Stop</button>
            
            <div class="time-inputs">
                Start: <input type="number" class="a-start" value="0" step="0.1">
                End: <input type="number" class="a-end" value="5" step="0.1">
            </div>

            <button class="ok-btn" id="ok-btn-${id}" onclick="trimSingleAudio('${id}')">Trim & OK</button>
            
            <div id="rec-preview-${id}" style="width:100%"></div>
        </div>`;
    document.getElementById('audioContainer').insertAdjacentHTML('beforeend', html);
}

// Initialize rows
addVideoRow();
addAudioRow();

// --- RECORDING ENGINE ---
async function startRecording(id) {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    mediaRecorder = new MediaRecorder(stream);
    audioChunks = [];

    mediaRecorder.ondataavailable = (e) => audioChunks.push(e.data);
    mediaRecorder.onstop = () => {
        const blob = new Blob(audioChunks, { type: 'audio/webm' });
        const url = URL.createObjectURL(blob);
        const row = document.getElementById(`a-row-${id}`);
        row.recordedBlob = blob; // Store for trimming
        
        document.getElementById(`rec-preview-${id}`).innerHTML = `
            <small>Recording ready:</small><br>
            <audio src="${url}" controls style="height:30px; width:200px"></audio>
        `;
    };

    mediaRecorder.start();
    document.getElementById(`rec-${id}`).classList.add('hidden');
    document.getElementById(`stop-${id}`).classList.remove('hidden');
}

function stopRecording(id) {
    mediaRecorder.stop();
    document.getElementById(`rec-${id}`).classList.remove('hidden');
    document.getElementById(`stop-${id}`).classList.add('hidden');
}

// --- SINGLE CLIP TRIMMING (INDIVIDUAL OK BUTTONS) ---
async function trimSingleVideo(id) {
    const row = document.getElementById(`v-row-${id}`);
    const file = row.querySelector('.v-file').files[0];
    if (!file) return alert("Please select a video file!");

    const fd = new FormData();
    fd.append("video", file);
    fd.append("start", row.querySelector('.v-start').value);
    fd.append("end", row.querySelector('.v-end').value);

    const res = await fetch(`${API_URL}/video/trim-single`, { method: 'POST', body: fd });
    const data = await res.json();
    
    document.getElementById('trimmedVideoGallery').innerHTML += `
        <div style="text-align:center">
            <video src="${API_URL + data.clip_url}" width="150" controls></video>
            <br><small>Trimmed</small>
        </div>`;
}

async function trimSingleAudio(id) {
    const row = document.getElementById(`a-row-${id}`);
    const okBtn = document.getElementById(`ok-btn-${id}`);
    let file = row.querySelector('.a-file').files[0];
    
    if (!file && row.recordedBlob) {
        file = new File([row.recordedBlob], "recording.webm", { type: "audio/webm" });
    }
    
    if (!file) return alert("Please upload a file or record audio first!");

    // UI Feedback: Show processing state
    const originalText = okBtn.innerText;
    okBtn.innerText = "⌛ Processing...";
    okBtn.disabled = true;

    try {
        const fd = new FormData();
        fd.append("audio", file);
        fd.append("start", row.querySelector('.a-start').value);
        fd.append("end", row.querySelector('.a-end').value);

        const res = await fetch(`${API_URL}/audio/trim-single`, { method: 'POST', body: fd });
        const data = await res.json();
        
        // Show the result in the gallery
        document.getElementById('trimmedAudioGallery').innerHTML += `
            <div class="clip-card">
                <audio src="${API_URL + data.clip_url}" controls></audio>
                <br><small>✅ Segment Added</small>
            </div>`;
    } catch (error) {
        console.error("Trim failed:", error);
        alert("Error processing audio format.");
    } finally {
        // Reset button
        okBtn.innerText = originalText;
        okBtn.disabled = false;
    }
}

// --- FULL MERGE LOGIC (STEP 1 & 3 MAIN BUTTONS) ---
async function mergeAllVideos() {
    const btn = document.querySelector('.primary-btn');
    const originalText = btn.innerText;
    
    // UI Feedback
    btn.innerText = "⏳ Syncing & Merging... (This may take a moment)";
    btn.disabled = true;
    btn.style.opacity = "0.7";

    const fd = new FormData();
    const rows = document.querySelectorAll('.row[id^="v-row-"]');
    rows.forEach(row => {
        const file = row.querySelector('.v-file').files[0];
        if (file) {
            fd.append("videos", file);
            fd.append("starts", row.querySelector('.v-start').value);
            fd.append("ends", row.querySelector('.v-end').value);
        }
    });

    try {
        const res = await fetch(`${API_URL}/video/preview`, { method: 'POST', body: fd });
        const data = await res.json();
        
        const vPreview = document.getElementById('vPreview');
        vPreview.src = API_URL + data.video + "?t=" + Date.now();
        
        document.getElementById('videoPreviewArea').classList.remove('hidden');
        vPreview.load(); // Force the browser to re-read the file metadata
    } catch (error) {
        console.error("Merge failed:", error);
        alert("An error occurred during video synchronization.");
    } finally {
        // Reset Button
        btn.innerText = originalText;
        btn.disabled = false;
        btn.style.opacity = "1";
    }
}

async function mergeAllAudios() {
    const fd = new FormData();
    const rows = document.querySelectorAll('.row[id^="a-row-"]');
    rows.forEach(row => {
        let file = row.querySelector('.a-file').files[0];
        if (!file && row.recordedBlob) {
            file = new File([row.recordedBlob], "rec.webm", { type: "audio/webm" });
        }
        if (file) {
            fd.append("audios", file);
            fd.append("starts", row.querySelector('.a-start').value);
            fd.append("ends", row.querySelector('.a-end').value);
        }
    });

    const res = await fetch(`${API_URL}/audio/preview`, { method: 'POST', body: fd });
    const data = await res.json();
    document.getElementById('aPreview').src = API_URL + data.audio + "?t=" + Date.now();
    document.getElementById('audioPreviewArea').classList.remove('hidden');
}

// --- STEP 2, 4 UTILS ---
// Updated confirm functions to handle the response
async function confirmVideo() { 
    const res = await fetch(`${API_URL}/video/confirm`, { method: 'POST' }); 
    const data = await res.json();
    alert(`Saved unique video: ${data.filename}`); 
}

async function confirmAudio() { 
    const res = await fetch(`${API_URL}/audio/confirm`, { method: 'POST' }); 
    const data = await res.json();
    alert(`Saved unique audio: ${data.filename}`); 
}
// Step 1: Global state to track mute choice

async function toggleAudio(mute) {
    // Update the global state
    isVideoMuted = mute; 
    
    const fd = new FormData();
    fd.append("mute", mute); 
    
    const res = await fetch(`${API_URL}/video/audio-toggle`, { method: 'POST', body: fd });
    const data = await res.json();
    
    const vPreview = document.getElementById('vPreview');
    // Visual indicator: sync the player's speaker icon with the choice
    vPreview.muted = mute; 
    
    // Force reload using the timestamp cache-buster
    vPreview.src = API_URL + data.video + "?t=" + Date.now();
    vPreview.load(); 
    vPreview.play();
}

async function finalMerge() {
    const finalBtn = document.querySelector('.final-btn');
    const finalArea = document.getElementById('finalArea');
    const downloadLink = document.getElementById('downloadLink');

    finalBtn.innerText = "⏳ Finalizing Masterpiece...";
    finalBtn.disabled = true;

    try {
        // We pass the GLOBAL isVideoMuted state, not the player property
        const res = await fetch(`${API_URL}/final/merge?muted=${isVideoMuted}`, { 
            method: 'POST' 
        });
        const data = await res.json();
        
        const videoUrl = API_URL + data.video + "?t=" + Date.now();
        const vidPlayer = document.getElementById('finalVid');
        
        vidPlayer.src = videoUrl;
        finalArea.classList.remove('hidden');

        // Prepare the download blob
        const videoBlob = await fetch(videoUrl).then(r => r.blob());
        const blobUrl = URL.createObjectURL(videoBlob);
        
        downloadLink.href = blobUrl;
        downloadLink.setAttribute('download', `final_video_${Date.now()}.mp4`);

    } catch (e) {
        console.error(e);
        alert("Final merge failed.");
    } finally {
        finalBtn.innerText = "🚀 Final Merge (Video + Audio)";
        finalBtn.disabled = false;
    }
}