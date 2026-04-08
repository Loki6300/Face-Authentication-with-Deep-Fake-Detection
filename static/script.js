// ─── Global State ─────────────────────────────────────────────────────────────
let videoStream  = null;
let currentMode  = 'login'; // 'login' | 'register'
let currentUser  = '';       // Only used during registration
let currentPass  = '';       // Only used during registration
let scanTimers   = [];

function $(id) { return document.getElementById(id); }

// ─── Navigation ───────────────────────────────────────────────────────────────
function showPage(pageId) {
    document.querySelectorAll('.glass-card').forEach(sec => {
        sec.classList.remove('active-section');
        sec.classList.add('hidden');
    });
    const target = document.getElementById(pageId);
    target.classList.remove('hidden');
    target.classList.add('active-section');
}

function showToast(message, type = 'success') {
    const toast = $('toast');
    const msg   = $('toast-msg');
    const icon  = $('toast-icon');

    toast.className = `toast ${type}`;
    msg.textContent  = message;
    icon.innerHTML   = type === 'success' ? '✓' : (type === 'error' ? '✕' : 'ℹ');

    toast.classList.add('show');
    setTimeout(() => toast.classList.remove('show'), 3500);
}

// ─── Webcam ───────────────────────────────────────────────────────────────────
async function startWebcam() {
    try {
        videoStream = await navigator.mediaDevices.getUserMedia({
            video: { facingMode: 'user', width: { ideal: 640 }, height: { ideal: 480 } },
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
        console.error('Camera error:', err);
        showToast('Cannot access webcam. Ensure permissions are granted.', 'error');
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

// ─── Form Field Visibility (mode-aware) ───────────────────────────────────────
function updateFormFields() {
    const isRegister = currentMode === 'register';

    // Credential fields — visible only in register mode
    const groupUser = $('input-group-username');
    const groupPass = $('input-group-password');
    if (groupUser) groupUser.style.display = isRegister ? '' : 'none';
    if (groupPass) groupPass.style.display = isRegister ? '' : 'none';

    // Login hero — visible only in login mode
    const loginHero = $('login-hero');
    if (loginHero) loginHero.style.display = isRegister ? 'none' : '';

    // Subtitle
    const subtitle = $('auth-subtitle');
    if (subtitle) {
        subtitle.textContent = isRegister
            ? 'Create your account with username, password & face'
            : 'No password needed — just your face';
    }

    // Scan button label
    const btnLabel = $('btn-scan-label');
    if (btnLabel) {
        btnLabel.textContent = isRegister ? '📷 Start Enrollment Scan' : '🔍 Scan My Face';
    }

    // Camera subtitle
    const camSub = $('camera-subtitle');
    if (camSub) {
        camSub.textContent = isRegister
            ? 'Keep your face centered for enrollment'
            : 'Keep your face centered — we\'ll identify you';
    }

    // Clear inputs when switching
    if (!isRegister) {
        const uEl = $('auth-username');
        const pEl = $('auth-password');
        if (uEl) uEl.value = '';
        if (pEl) pEl.value = '';
        currentUser = '';
        currentPass = '';
    }
}

// ─── Mode Toggle ──────────────────────────────────────────────────────────────
function setModeAndToast(mode) {
    currentMode = (mode === 'register') ? 'register' : 'login';

    const pill = $('mode-pill');
    if (pill) {
        pill.textContent = currentMode.toUpperCase();
        pill.className   = 'pill pill-info';
    }

    const modeChip = $('chip-mode');
    if (modeChip) modeChip.textContent = `MODE: ${currentMode.toUpperCase()}`;

    const switchText = $('switch-text');
    const switchBtn  = $('switch-mode-btn');
    if (switchText && switchBtn) {
        if (currentMode === 'register') {
            switchText.textContent = 'Already have an account?';
            switchBtn.textContent  = 'Back to login';
        } else {
            switchText.textContent = 'New user?';
            switchBtn.textContent  = 'Register here';
        }
    }

    updateFormFields();
    showToast(`${currentMode.toUpperCase()} mode selected`, 'info');
}

function toggleAuthMode() {
    setModeAndToast(currentMode === 'register' ? 'login' : 'register');
}

// ─── Scan Steps ───────────────────────────────────────────────────────────────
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
    setStepState('step-face',     'active');
    setStepState('step-live',     '');
    setStepState('step-deepfake', '');
    setStepState('step-match',    '');
}

function updateCameraChips() {
    const userChip = $('chip-user');
    const modeChip = $('chip-mode');
    // In login mode the user is not yet known
    if (userChip) userChip.textContent = currentMode === 'register'
        ? `USER: ${currentUser || '—'}`
        : 'USER: Scanning...';
    if (modeChip) modeChip.textContent = `MODE: ${currentMode.toUpperCase()}`;
}

// ─── Registration Validation ──────────────────────────────────────────────────
function validateRegisterForm() {
    const user = ($('auth-username')?.value || '').trim();
    const pass = ($('auth-password')?.value || '');
    const passEl = $('auth-password');

    const setError = (msg) => {
        showToast(msg, 'error');
        if (passEl) {
            passEl.classList.add('input-error', 'shake');
            setTimeout(() => passEl.classList.remove('shake'), 500);
            setTimeout(() => passEl.classList.remove('input-error'), 3000);
            passEl.focus();
        }
        return false;
    };

    if (!user) { showToast('Please enter a username.', 'error'); return false; }
    if (!/^[a-zA-Z0-9]+$/.test(user)) {
        showToast('Username must contain only letters and numbers.', 'error');
        return false;
    }

    if (pass.length < 8) {
        return setError('Password must be at least 8 characters (e.g., Loki@248).');
    }

    // 1st letter should be capital only
    if (!/^[A-Z]/.test(pass)) {
        return setError("Password's 1st letter must be capital (e.g., Loki@248).");
    }

    // No other capitals allowed
    if (/[A-Z]/.test(pass.substring(1))) {
        return setError("Only the 1st letter should be capital (all others lowercase).");
    }

    const hasLetter  = /[A-Za-z]/.test(pass);
    const hasDigit   = /\d/.test(pass);
    const hasSpecial = /[@!#$%&*?]/.test(pass);

    if (!hasLetter || !hasDigit || !hasSpecial) {
        return setError('Use a strong password like Loki@248 (8+ chars, 1st letter capital, number, symbol).');
    }

    return true;
}

// ─── Start Scan ───────────────────────────────────────────────────────────────
async function startFaceScan() {
    if (currentMode === 'register') {
        if (!validateRegisterForm()) return;
        currentUser = ($('auth-username')?.value || '').trim();
        currentPass = ($('auth-password')?.value || '');
    } else {
        currentUser = '';
        currentPass = '';
    }

    updateCameraChips();
    showPage('page-camera');
    resetScanSteps();

    const camStarted = await startWebcam();
    if (!camStarted) {
        showPage('page-auth');
        return;
    }

    const video = $('live-feed');
    if (video) {
        // Virtual Camera Defense
        const track = video.srcObject.getVideoTracks()[0];
        const label = track.label.toLowerCase();
        if (label.includes('obs') || label.includes('virtual') || label.includes('camtasia') || label.includes('snap')) {
            showToast('Virtual cameras are not allowed for security reasons.', 'error');
            stopWebcam();
            showPage('page-auth');
            return;
        }
    }

    if (currentMode === 'login') {
        runAdvancedLoginSequence();
    } else {
        runStandardScanSequence();
    }
}

function cancelScan() {
    clearScanTimers();
    stopWebcam();

    const loader = $('scan-loader');
    const bbox   = $('scan-bbox');
    const status = $('scan-status');

    loader?.classList.remove('active');
    bbox?.classList.remove('scanning');
    if (status) status.textContent = 'Detecting face...';
    
    const prompt = $('challenge-prompt');
    if (prompt) prompt.style.display = 'none';

    resetScanSteps();
    showPage('page-auth');
}

// ─── Scan Sequence (animated steps) ──────────────────────────────────────────

function runStandardScanSequence() {
    const loader = $('scan-loader');
    const status = $('scan-status');
    const bbox   = $('scan-bbox');

    loader.classList.add('active');
    bbox.classList.add('scanning');

    clearScanTimers();
    resetScanSteps();

    const steps = ['Detecting face...', 'Checking liveness...', 'Analyzing deepfake...', 'Saving enrollment...'];
    status.textContent = steps[0];

    scanTimers.push(setTimeout(() => {
        setStepState('step-face', 'done');
        setStepState('step-live', 'active');
        status.textContent = steps[1];
    }, 1100));

    scanTimers.push(setTimeout(() => {
        setStepState('step-live', 'done');
        setStepState('step-deepfake', 'active');
        status.textContent = steps[2];
    }, 2400));

    scanTimers.push(setTimeout(() => {
        setStepState('step-deepfake', 'done');
        setStepState('step-match', 'active');
        status.textContent = steps[3];
        finishStandardScan();
    }, 3800));
}

async function runAdvancedLoginSequence() {
    const status = $('scan-status');
    const bbox   = $('scan-bbox');
    const prompt = $('challenge-prompt');
    const title  = $('challenge-title');
    const text   = $('challenge-text');

    bbox.classList.add('scanning');
    clearScanTimers();
    resetScanSteps();

    const challenges = ['blink', 'smile', 'move_head'];
    const selectedChallenge = challenges[Math.floor(Math.random() * challenges.length)];
    
    // UI Updates
    prompt.style.display = 'block';
    
    if (selectedChallenge === 'blink') {
        text.textContent = "Blink naturally 1 time";
    } else if (selectedChallenge === 'smile') {
        text.textContent = "Smile widely for the camera";
    } else {
        text.textContent = "Turn your head left, then right";
    }

    setStepState('step-face', 'done');
    setStepState('step-live', 'active');
    status.textContent = "Perform the challenge...";

    // Capture ~20 frames over 2 seconds (roughly 10 fps) to catch fast blinks
    let frames = [];
    for (let i = 0; i < 20; i++) {
        frames.push(captureFrame(0.4)); // low quality for sequence to save bandwidth
        await new Promise(r => setTimeout(r, 100));
    }

    // Flash Test
    status.textContent = "Hold still for flash test...";
    setStepState('step-live', 'done');
    setStepState('step-deepfake', 'active');
    
    const colors = ['red', 'green', 'blue'];
    const colorMatrix = {'red': '#FF0000', 'green': '#00FF00', 'blue': '#0000FF'};
    const selectedColor = colors[Math.floor(Math.random() * colors.length)];
    
    const overlay = $('flash-overlay');
    overlay.style.backgroundColor = colorMatrix[selectedColor];
    overlay.style.opacity = '1.0';
    overlay.style.display = 'block';
    overlay.style.mixBlendMode = 'screen';
    
    // Wait for screen to light up face
    await new Promise(r => setTimeout(r, 300));
    const flashFrame = captureFrame(0.88);
    overlay.style.display = 'none';

    setStepState('step-deepfake', 'done');
    setStepState('step-match', 'active');
    status.textContent = "Identifying...";
    prompt.style.display = 'none';
    
    // Package and send
    stopWebcam();
    const payload = {
        challenge_type: selectedChallenge,
        challenge_frames: frames,
        flash_frame: flashFrame,
        flash_color: selectedColor
    };
    bbox.classList.remove('scanning');
    
    const response = await sendAdvancedLoginAPI(payload);
    buildResultsUI(response);
}

// ─── Capture & API ────────────────────────────────────────────────────────────
function captureFrame(quality = 0.88) {
    const video  = $('live-feed');
    const canvas = $('capture-canvas');
    if (!video || !canvas) return null;
    if (!video.videoWidth || !video.videoHeight) return null;

    canvas.width  = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL('image/jpeg', quality);
}

async function sendToAPI(imageBase64) {
    // Only used for Registration now
    const endpoint = '/api/register';
    const body = { username: currentUser, password: currentPass, image: imageBase64 };

    let response;
    try {
        response = await fetch(endpoint, {
            method:  'POST',
            headers: { 'Content-Type': 'application/json' },
            body:    JSON.stringify(body)
        });
    } catch (networkErr) {
        console.error('Network error:', networkErr);
        return { success: false, username: 'Unknown', message: 'Cannot reach the server. Is it running?' };
    }

    let data;
    try {
        data = await response.json();
    } catch {
        return { success: false, username: 'Unknown', message: `Server error (HTTP ${response.status})` };
    }

    // Attach HTTP status for callers that need it
    data._httpStatus = response.status;

    // Special messages for known HTTP codes
    if (response.status === 503) {
        data.message = data.message || 'face_recognition library not installed on the server. Run: pip install face-recognition';
    }

    return data;
}

async function sendAdvancedLoginAPI(payload) {
    let response;
    try {
        response = await fetch('/api/login', {
            method:  'POST',
            headers: { 'Content-Type': 'application/json' },
            body:    JSON.stringify(payload)
        });
    } catch (networkErr) {
        console.error('Network error:', networkErr);
        return { success: false, username: 'Unknown', message: 'Cannot reach the server. Is it running?' };
    }

    let data;
    try {
        data = await response.json();
    } catch {
        return { success: false, username: 'Unknown', message: `Server error (HTTP ${response.status})` };
    }
    data._httpStatus = response.status;
    return data;
}

async function finishStandardScan() {
    clearScanTimers();
    const loader = $('scan-loader');
    const bbox   = $('scan-bbox');
    loader?.classList.remove('active');
    bbox?.classList.remove('scanning');
    setStepState('step-match', 'done');

    const imageBase64 = captureFrame();
    stopWebcam();

    if (!imageBase64) {
        showToast('Capture failed. Try again with a clearer view.', 'error');
        showPage('page-auth');
        return;
    }

    const data = await sendToAPI(imageBase64);
    buildResultsUI(data);
}
// ─── Results UI ───────────────────────────────────────────────────────────────
function buildResultsUI(data) {
    showPage('page-result');

    // Ensure data is always a safe object
    if (!data || typeof data !== 'object') {
        data = { success: false, username: 'Unknown', message: 'No response from server.' };
    }

    const ui = {
        name:      $('result-username'),
        nameLabel: $('result-username-label'),
        ring:      $('result-avatar-ring'),
        deepfake:  $('result-deepfake'),
        liveness:  $('result-liveness'),
        match:     $('result-match'),
        verdict:   $('final-verdict'),
        msg:       $('final-message'),
        sub:       $('final-sub')
    };

    const scoreBars = {
        deepfake: $('score-deepfake'),
        liveness: $('score-liveness'),
        match:    $('score-match')
    };

    // ── Username display ──
    if (currentMode === 'login') {
        // Server detects the user — use data.username (never currentUser)
        const detectedUser = (data.username && data.username !== 'Unknown')
            ? data.username
            : 'Unknown';
        ui.name.textContent = detectedUser;
        // Update chip on result page header too
        const chip = $('chip-user');
        if (chip) chip.textContent = `USER: ${detectedUser}`;
        if (ui.nameLabel) {
            ui.nameLabel.style.display = '';
            ui.nameLabel.textContent = detectedUser === 'Unknown'
                ? 'Face not recognized'
                : '✓ Identified User';
        }
    } else {
        ui.name.textContent = currentUser || '—';
        if (ui.nameLabel) {
            ui.nameLabel.style.display = '';
            ui.nameLabel.textContent   = 'Registered User';
        }
    }

    // ── Metric values ──
    let deepStatus, liveStatus, matchStatus, deepScore, liveScore, matchScore;

    if (data?.deepfake && typeof data.deepfake === 'object') {
        // Old / register format
        deepStatus  = data.deepfake.status;
        liveStatus  = data.liveness?.status;
        matchStatus = data.match?.status;
        deepScore   = Number(data.deepfake.score ?? (deepStatus === 'REAL' ? 100 : 0));
        liveScore   = liveStatus === 'PASS' ? 100 : (liveStatus === 'FAIL' ? 0 : 50);
        matchScore  = matchStatus === 'MATCH'
            ? Math.max(65, Math.min(100, Math.round((1 - Number(data.match?.distance ?? 0)) * 100)))
            : (matchStatus === 'NOT MATCH' ? 20 : 50);
    } else {
        // New flat format
        deepStatus = data?.deepfake;
        liveStatus = data?.liveness;
        matchStatus = (data?.success || data?.username && data.username !== 'Unknown') ? 'MATCH' : 'NOT MATCH';
        
        deepScore  = Number(data?.confidence ?? (deepStatus === 'REAL' ? 100 : 0));
        liveScore  = liveStatus === 'PASS' ? 100 : (liveStatus === 'FAIL' ? 0 : 50);
        matchScore = matchStatus === 'MATCH' ? 95 : 20;
    }

    ui.deepfake.textContent = deepStatus || '—';
    ui.deepfake.className   = `metric-value ${deepStatus === 'REAL' ? 'pass' : (deepStatus === 'FAKE' ? 'fail' : '')}`.trim();

    ui.liveness.textContent = liveStatus || '—';
    ui.liveness.className   = `metric-value ${liveStatus === 'PASS' ? 'pass' : (liveStatus === 'FAIL' ? 'fail' : '')}`.trim();

    ui.match.textContent    = matchStatus || '—';
    ui.match.className      = `metric-value ${matchStatus === 'MATCH' ? 'pass' : (matchStatus === 'NOT MATCH' ? 'fail' : '')}`.trim();

    // ── Score bars ──
    const setBar = (el, score, good) => {
        if (!el) return;
        el.classList.remove('good', 'bad');
        el.classList.add(good ? 'good' : 'bad');
        el.style.width = `${Math.max(0, Math.min(100, score))}%`;
    };

    setBar(scoreBars.deepfake, deepScore,  deepStatus  === 'REAL');
    setBar(scoreBars.liveness, liveScore,  liveStatus  === 'PASS');
    setBar(scoreBars.match,    matchScore, matchStatus === 'MATCH');

    // ── Final verdict ──
    const granted = data?.success === true;
    if (granted) {
        ui.ring.className    = 'avatar-ring success';
        ui.verdict.className = 'final-verdict granted';
        ui.msg.textContent   = '✅ ACCESS GRANTED';
        ui.sub.textContent   = data?.message || 'All security checks passed';
    } else {
        ui.ring.className    = 'avatar-ring error';
        ui.verdict.className = 'final-verdict denied';
        ui.msg.textContent   = '🚫 ACCESS DENIED';
        ui.sub.textContent   = data?.message || 'Security validation failed';
    }
}

// ─── Initialise ───────────────────────────────────────────────────────────────

async function checkServerStatus() {
    try {
        const res  = await fetch('/api/status');
        if (!res.ok) return;
        const info = await res.json();

        // Show banner if face_recognition is not available
        if (!info.face_recognition_available) {
            const banner = $('fr-banner');
            if (banner) banner.style.display = '';

            // Disable the scan button in login mode with a tooltip
            const btn = $('btn-start-scan');
            if (btn && currentMode === 'login') {
                btn.disabled = true;
                btn.title    = 'face_recognition not installed on server';
                const label  = $('btn-scan-label');
                if (label) label.textContent = '⚠ face_recognition missing';
            }
        }

        // Warn if users exist but none have proper face encodings
        if (info.face_recognition_available &&
            info.total_users > 0 &&
            info.users_with_face_encoding === 0) {
            setTimeout(() => {
                showToast(
                    `All ${info.total_users} user(s) need to re-register with face scan enabled.`,
                    'info'
                );
            }, 800);
        }

        console.log('[Status]', info);
    } catch (e) {
        console.warn('[Status] Could not reach /api/status:', e);
    }
}

setModeAndToast('login');
checkServerStatus();
