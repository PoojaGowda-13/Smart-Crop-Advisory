const input = document.getElementById('disease-file');
const preview = document.getElementById('preview');
const drop = document.getElementById('dropzone');
const cameraBtn = document.getElementById('camera-button');
const cameraPanel = document.getElementById('camera-panel');
const video = document.getElementById('camera-video');
const canvas = document.getElementById('camera-canvas');
const cameraError = document.getElementById('camera-error');
const captureBtn = document.getElementById('capture-btn');
const switchBtn = document.getElementById('switch-camera-btn');
const retakeBtn = document.getElementById('retake-btn');
const usePhotoBtn = document.getElementById('use-photo-btn');
const closeCameraBtn = document.getElementById('close-camera-btn');

let activeStream = null;
let facingMode = 'environment';

function t(key, fallback) {
  return (window.appI18n && window.appI18n.get(key)) || fallback;
}

function setFile(file) {
  if (!file) return;
  if (!['image/jpeg', 'image/png'].includes(file.type)) {
    alert(t('invalid_file', 'Only JPG, JPEG and PNG files are allowed'));
    return;
  }
  input._file = file;
  preview.src = URL.createObjectURL(file);
  preview.style.display = 'block';
}

input.addEventListener('change', () => setFile(input.files[0]));
drop.addEventListener('dragover', e => e.preventDefault());
drop.addEventListener('drop', e => {
  e.preventDefault();
  setFile(e.dataTransfer.files[0]);
});

function stopCameraStream() {
  if (activeStream) {
    activeStream.getTracks().forEach(track => track.stop());
    activeStream = null;
  }
  video.srcObject = null;
}

function showCameraError(msg) {
  cameraError.textContent = msg;
  cameraError.classList.remove('hidden');
}

function clearCameraError() {
  cameraError.textContent = '';
  cameraError.classList.add('hidden');
}

async function startCamera() {
  clearCameraError();
  cameraPanel.classList.remove('hidden');
  canvas.classList.add('hidden');
  video.classList.remove('hidden');
  captureBtn.classList.remove('hidden');
  switchBtn.classList.remove('hidden');
  retakeBtn.classList.add('hidden');
  usePhotoBtn.classList.add('hidden');

  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    showCameraError(t('camera_unsupported', 'Camera access requires HTTPS or localhost in a supported browser. Please upload an image from your gallery.'));
    captureBtn.classList.add('hidden');
    switchBtn.classList.add('hidden');
    return;
  }

  stopCameraStream();
  try {
    activeStream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: facingMode }, width: { ideal: 1280 }, height: { ideal: 720 } },
      audio: false,
    });
  } catch (err) {
    if (err.name === 'OverconstrainedError' || err.name === 'ConstraintNotSatisfiedError') {
      try {
        activeStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
      } catch (fallbackErr) {
        handleCameraFailure(fallbackErr);
        return;
      }
    } else {
      handleCameraFailure(err);
      return;
    }
  }

  video.srcObject = activeStream;
  try {
    await video.play();
  } catch (_) {
    // autoplay handles playback
  }
}

function handleCameraFailure(err) {
  captureBtn.classList.add('hidden');
  switchBtn.classList.add('hidden');
  if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
    showCameraError(t('camera_denied', 'Camera permission was denied. Allow camera access in your browser settings or upload an image from your gallery.'));
  } else if (err.name === 'NotFoundError' || err.name === 'DevicesNotFoundError') {
    showCameraError(t('camera_not_found', 'No camera device was found. Please upload an image from your gallery.'));
  } else {
    showCameraError(t('camera_error', 'Unable to access the camera. Please check permissions or upload an image from your gallery.'));
  }
}

cameraBtn.addEventListener('click', () => {
  startCamera();
});

switchBtn.addEventListener('click', () => {
  facingMode = facingMode === 'environment' ? 'user' : 'environment';
  startCamera();
});

captureBtn.addEventListener('click', () => {
  if (!video.videoWidth || !video.videoHeight) return;
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  const ctx = canvas.getContext('2d');
  ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
  video.classList.add('hidden');
  canvas.classList.remove('hidden');
  captureBtn.classList.add('hidden');
  switchBtn.classList.add('hidden');
  retakeBtn.classList.remove('hidden');
  usePhotoBtn.classList.remove('hidden');
});

retakeBtn.addEventListener('click', () => {
  canvas.classList.add('hidden');
  video.classList.remove('hidden');
  captureBtn.classList.remove('hidden');
  switchBtn.classList.remove('hidden');
  retakeBtn.classList.add('hidden');
  usePhotoBtn.classList.add('hidden');
});

usePhotoBtn.addEventListener('click', () => {
  canvas.toBlob(blob => {
    if (!blob) return;
    const file = new File([blob], `leaf-capture-${Date.now()}.jpg`, { type: 'image/jpeg' });
    setFile(file);
    stopCameraStream();
    cameraPanel.classList.add('hidden');
  }, 'image/jpeg', 0.92);
});

closeCameraBtn.addEventListener('click', () => {
  stopCameraStream();
  cameraPanel.classList.add('hidden');
});

window.addEventListener('beforeunload', stopCameraStream);

document.getElementById('disease-submit').addEventListener('click', async () => {
  const file = input._file || input.files[0];
  if (!file) {
    alert(t('disease_upload', 'Drag and drop or choose an image'));
    return;
  }
  const form = new FormData();
  form.append('image', file);
  form.append('lang', document.documentElement.lang || 'en');
  const loading = document.getElementById('disease-loading');
  loading.classList.remove('hidden');

  try {
    const r = await fetch('/api/disease/predict', { method: 'POST', body: form });
    const j = await r.json();
    loading.classList.add('hidden');
    const el = document.getElementById('disease-result');
    if (j.status !== 'success') {
      el.innerHTML = `<div class="alert error">${j.message}</div>`;
      return;
    }

    const topHtml = j.data.top3.map((x, i) => `
      <div class="pred-item">
        <div class="pred-row">
          <strong>${i + 1}. ${x.class_name.replace(/___/g, ' — ').replace(/_/g, ' ')}</strong>
          <span>${x.confidence}%</span>
        </div>
        <div class="conf-bar"><div class="conf-fill" style="width:${Math.min(100, x.confidence)}%"></div></div>
      </div>
    `).join('');

    const d = j.data.disease;
    const detailHtml = d ? `
      <div class="card detail-card">
        <div class="detail-head">
          <h3>${d.name}</h3>
          <span class="severity">${d.severity}</span>
        </div>
        <p><strong>${t('symptoms', 'Symptoms')}:</strong> ${d.symptoms}</p>
        ${d.causes ? `<p><strong>${t('causes', 'Causes')}:</strong> ${d.causes}</p>` : ''}
        <p><strong>${t('prevention', 'Prevention')}:</strong> ${d.prevention}</p>
        ${d.organic ? `<p><strong>${t('organic_treatment', 'Organic treatment')}:</strong> ${d.organic}</p>` : ''}
        ${d.chemical ? `<p><strong>${t('chemical_treatment', 'Chemical treatment')}:</strong> ${d.chemical}</p>` : ''}
        ${d.disclaimer ? `<p class="advisory-note">${d.disclaimer}</p>` : ''}
        <a class="btn secondary" href="/diseases/${d.id}">${t('disease_details', 'Disease details')}</a>
      </div>
    ` : '';

    el.innerHTML = (j.data.uncertain ? `<div class="alert error">${j.message}</div>` : '') +
      `<div class="card">${topHtml}</div>` + detailHtml;
  } catch (err) {
    loading.classList.add('hidden');
    document.getElementById('disease-result').innerHTML = `<div class="alert error">${t('server_error', 'The server encountered an unexpected error')}</div>`;
  }
});
