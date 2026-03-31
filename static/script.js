// --- Global State ---
let videoStream = null;
let currentMode = 'login'; // 'login' | 'register'
let currentUser = '';
let currentPass = '';
let scanTimers = [];

function $(id) {
    return document.getElementById(id);
}

// --- Navigation ---
function showPage(pageId) {
    document.querySelectorAll('.glass-card').forEach(sec => sec.classList.remove('active-section', 'hidden'));
    document.querySelectorAll('.glass-card').forEach(sec => {
        if(sec.id !== pageId) sec.classList.add('hidden');
    });
    document.getElementById(pageId).classList.add('active-section');
}

function showToast(message, type = 'success') {
    const toast = document.getElementById('toast');
    const msg = document.getElementById('toast-msg');
    const icon = document.getElementById('toast-icon');
    
    toast.className = `toast ${type}`;
    msg.textContent = message;
    icon.innerHTML = type === 'success' ? '✓' : (type === 'error' ? '✕' : 'ℹ');
    
    toast.classList.add('show');
    setTimeout(() => toast.classList.remove('show'), 3000);
}

async function startWebcam() {
    try {
        videoStream = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: 'user' },
            audio: false
        });

        const video = $('live-feed');
        if (!video) return false;

        video.style.display = 'block';
        video.srcObject = videoStream;
        await video.play();

        const inner = video.closest('.webcam-placeholder-inner');
        if (inner) inner.classList.add('webcam-live');
        return true;
    } catch (err) {
        console.error("Camera error:", err);
        showToast("Cannot access webcam. Ensure permissions are granted.", "error");
        return false;
    }
}

function stopWebcam() {
    if (videoStream) {
        videoStream.getTracks().forEach(track => track.stop());
        videoStream = null;
    }

    const video = $('live-feed');
    if (video) {
        video.style.display = 'none';
        const inner = video.closest('.webcam-placeholder-inner');
        if (inner) inner.classList.remove('webcam-live');
    }
}

function setModeAndToast(mode) {
    currentMode = mode === 'register' ? 'register' : 'login';
    const pill = document.getElementById('mode-pill');
    pill.textContent = currentMode.toUpperCase();
    pill.className = `pill pill-info`;

    const modeChip = document.getElementById('chip-mode');
    if (modeChip) modeChip.textContent = `MODE: ${currentMode.toUpperCase()}`;
    const startBtn = $('btn-start-scan');
    if (startBtn) {
        startBtn.textContent = currentMode === 'register' ? "Start Enrollment Scan" : "Start Face Scan";
    }

    const switchText = $('switch-text');
    const switchBtn = $('switch-mode-btn');
    if (switchText && switchBtn) {
        if (currentMode === 'register') {
            switchText.textContent = "Already have an account?";
            switchBtn.textContent = "Back to login";
        } else {
            switchText.textContent = "New user?";
            switchBtn.textContent = "Register here";
        }
    }

    showToast(`${currentMode.toUpperCase()} mode selected`, "info");
}

function toggleAuthMode() {
    setModeAndToast(currentMode === 'register' ? 'login' : 'register');
}

function updateCameraHeaderChips() {
    const userChip = document.getElementById('chip-user');
    const modeChip = document.getElementById('chip-mode');
    if (userChip) userChip.textContent = `USER: ${currentUser || '—'}`;
    if (modeChip) modeChip.textContent = `MODE: ${currentMode.toUpperCase()}`;
}

function clearScanTimers() {
    scanTimers.forEach(t => clearTimeout(t));
    scanTimers = [];
}

function setStepState(stepId, state) {
    const step = $(stepId);
    if (!step) return;
    step.classList.remove('active', 'done');
    if (state) step.classList.add(state);
}

function resetScanSteps() {
    setStepState('step-face', 'active');
    setStepState('step-live', '');
    setStepState('step-deepfake', '');
    setStepState('step-match', '');
}

function handleForgotPassword() {
    const user = ($('auth-username')?.value || '').trim();
    if (!user) {
        showToast("Enter your username first to request a reset.", "info");
        return;
    }
    // Placeholder behaviour – replace with real reset flow later.
    showToast(`Password reset not set up yet. Contact admin for user '${user}'.`, "info");
}

function validateAuthForm() {
    const user = ($('auth-username')?.value || '').trim();
    const pass = ($('auth-password')?.value || '');

    const usernameOk = /^[a-zA-Z0-9]+$/.test(user);
    if (!usernameOk) {
        showToast("Username must contain only letters and numbers.", "error");
        return false;
    }

    if (currentMode === 'register') {
        const lenOk = pass.length >= 8;
        const hasLetter = /[A-Za-z]/.test(pass);
        const hasDigit = /\d/.test(pass);
        const hasSpecial = /[@!#$%&*?]/.test(pass);

        if (!lenOk || !hasLetter || !hasDigit || !hasSpecial) {
            showToast("Use a strong password like loki@79 (8+ chars, letter, number, symbol).", "error");
            return false;
        }
    }

    return true;
}

async function startFaceScan() {
    const user = ($('auth-username')?.value || '').trim();
    const pass = ($('auth-password')?.value || '');

    if (!user) return showToast("Please enter a username", "error");
    if (!pass) return showToast("Please enter a password", "error");
    if (!validateAuthForm()) return;

    currentUser = user;
    currentPass = pass;
    updateCameraHeaderChips();

    showPage('page-camera');
    resetScanSteps();
    const camStarted = await startWebcam();
    if (!camStarted) {
        showPage('page-auth');
        return;
    }

    runScanSequence();
}

function cancelScan() {
    clearScanTimers();

    // Release camera immediately
    stopWebcam();

    const loader = document.getElementById('scan-loader');
    const bbox = document.getElementById('scan-bbox');
    const status = document.getElementById('scan-status');

    loader?.classList.remove('active');
    bbox?.classList.remove('scanning');
    if (status) status.textContent = "Detecting face...";
    resetScanSteps();

    showPage('page-auth');
}

function runScanSequence() {
    const loader = document.getElementById('scan-loader');
    const status = document.getElementById('scan-status');
    const bbox = document.getElementById('scan-bbox');
    
    loader.classList.add('active');
    bbox.classList.add('scanning');
    
    clearScanTimers();
    resetScanSteps();

    // Status sequence required by spec
    status.textContent = "Detecting face...";
    
    scanTimers.push(setTimeout(() => {
        setStepState('step-face', 'done');
        setStepState('step-live', 'active');
        status.textContent = "Checking liveness...";
    }, 1100));

    scanTimers.push(setTimeout(() => {
        setStepState('step-live', 'done');
        setStepState('step-deepfake', 'active');
        status.textContent = "Analyzing deepfake...";
    }, 2400));

    scanTimers.push(setTimeout(() => {
        setStepState('step-deepfake', 'done');
        setStepState('step-match', 'active');
        finishScan();
    }, 3800));
}

function captureFrame() {
    const video = $('live-feed');
    const canvas = $('capture-canvas');
    if (!video || !canvas) return null;

    if (!video.videoWidth || !video.videoHeight) return null;

    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;

    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL('image/jpeg', 0.85);
}

async function sendToAPI(imageBase64) {
    const endpoint = currentMode === 'register' ? '/api/register' : '/api/login';

    const response = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            username: currentUser,
            password: currentPass,
            image: imageBase64
        })
    });

    try {
        return await response.json();
    } catch {
        return { success: false, message: `Server error (${response.status})` };
    }
}

async function finishScan() {
    clearScanTimers();
    const loader = document.getElementById('scan-loader');
    const bbox = document.getElementById('scan-bbox');
    loader?.classList.remove('active');
    bbox?.classList.remove('scanning');
    setStepState('step-match', 'done');

    const imageBase64 = captureFrame();
    stopWebcam();

    if (!imageBase64) {
        showToast("Capture failed. Try again with a clearer view.", "error");
        showPage('page-auth');
        return;
    }

    let apiData = null;
    try {
        apiData = await sendToAPI(imageBase64);
    } catch (err) {
        console.error("API Error:", err);
        showToast("Server communication failed", "error");
        showPage('page-auth');
        return;
    }

    buildResultsUI(apiData);
}

function buildResultsUI(data) {
    showPage('page-result');
    
    const ui = {
        name: document.getElementById('result-username'),
        ring: document.getElementById('result-avatar-ring'),
        deepfake: document.getElementById('result-deepfake'),
        liveness: document.getElementById('result-liveness'),
        match: document.getElementById('result-match'),
        verdict: document.getElementById('final-verdict'),
        msg: document.getElementById('final-message'),
        sub: document.getElementById('final-sub')
    };

    const scoreBars = {
        deepfake: $('score-deepfake'),
        liveness: $('score-liveness'),
        match: $('score-match')
    };

    ui.name.textContent = currentUser;

    const deepStatus = data?.deepfake?.status;
    const liveStatus = data?.liveness?.status;
    const matchStatus = data?.match?.status;

    ui.deepfake.textContent = deepStatus || '—';
    ui.deepfake.className = `metric-value ${deepStatus === 'REAL' ? 'pass' : (deepStatus === 'FAKE' ? 'fail' : '')}`.trim();

    ui.liveness.textContent = liveStatus || '—';
    ui.liveness.className = `metric-value ${liveStatus === 'PASS' ? 'pass' : (liveStatus === 'FAIL' ? 'fail' : '')}`.trim();

    ui.match.textContent = matchStatus || '—';
    ui.match.className = `metric-value ${matchStatus === 'MATCH' ? 'pass' : (matchStatus === 'NOT MATCH' ? 'fail' : '')}`.trim();

    // Map API results to bars (0-100)
    const deepScore = Number(data?.deepfake?.score ?? (deepStatus === 'REAL' ? 100 : 0));
    const liveScore = liveStatus === 'PASS' ? 100 : (liveStatus === 'FAIL' ? 0 : 50);
    const matchDistance = Number(data?.match?.distance ?? 0);
    const matchScore = matchStatus === 'MATCH'
        ? Math.max(65, Math.min(100, Math.round((1 - matchDistance) * 100)))
        : (matchStatus === 'NOT MATCH' ? 20 : 50);

    const setBar = (el, score, good) => {
        if (!el) return;
        el.classList.remove('good', 'bad');
        el.classList.add(good ? 'good' : 'bad');
        el.style.width = `${Math.max(0, Math.min(100, score))}%`;
    };

    setBar(scoreBars.deepfake, deepScore, deepStatus === 'REAL');
    setBar(scoreBars.liveness, liveScore, liveStatus === 'PASS');
    setBar(scoreBars.match, matchScore, matchStatus === 'MATCH');

    const granted = data?.success === true;
    if (granted) {
        ui.ring.className = "avatar-ring success";
        ui.verdict.className = "final-verdict granted";
        ui.msg.textContent = "ACCESS GRANTED";
        ui.sub.textContent = data?.message || "All security checks passed";
    } else {
        ui.ring.className = "avatar-ring error";
        ui.verdict.className = "final-verdict denied";
        ui.msg.textContent = "ACCESS DENIED";
        ui.sub.textContent = data?.message || "Security validation failed";
    }
}

// Default mode at load
setModeAndToast('login');
