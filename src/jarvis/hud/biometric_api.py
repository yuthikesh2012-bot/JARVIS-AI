import secrets
from typing import Any, Dict
from fastapi import APIRouter
from fastapi.responses import HTMLResponse
from jarvis.security import biometrics

router = APIRouter(tags=["biometrics"])
_SESSION_STATE: Dict[str, Any] = {"unlocked": False, "method": None, "token": None}


@router.get("/api/auth/status")
def auth_status() -> Dict[str, Any]:
    return {
        "unlocked": _SESSION_STATE["unlocked"],
        "method": _SESSION_STATE["method"],
        "face_enrolled": biometrics.FACE_MODEL_PATH.exists(),
    }


@router.post("/api/auth/windows-hello")
def auth_windows_hello() -> Dict[str, Any]:
    res = biometrics.verify_windows_hello("Unlock J.A.R.V.I.S. Tactical HUD")
    if res.get("verified"):
        _SESSION_STATE.update({"unlocked": True, "method": "windows_hello", "token": secrets.token_hex(16)})
    return {**res, "unlocked": _SESSION_STATE["unlocked"]}


@router.post("/api/auth/face/enroll")
def auth_face_enroll() -> Dict[str, Any]:
    return biometrics.enroll_face()


@router.post("/api/auth/face/verify")
def auth_face_verify() -> Dict[str, Any]:
    res = biometrics.verify_face()
    if res.get("verified"):
        _SESSION_STATE.update({"unlocked": True, "method": "face_id", "token": secrets.token_hex(16)})
    return {**res, "unlocked": _SESSION_STATE["unlocked"]}


@router.post("/api/auth/lock")
def auth_lock() -> Dict[str, Any]:
    _SESSION_STATE.update({"unlocked": False, "method": None, "token": None})
    return {"unlocked": False}


@router.get("/lock", response_class=HTMLResponse)
def lock_page() -> str:
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>J.A.R.V.I.S. // Biometric Gate</title>
<style>
  body { background:#09090b; color:#f4f4f5; font-family:Segoe UI,system-ui,sans-serif; display:flex; align-items:center; justify-content:center; height:100vh; margin:0; }
  .panel { background:rgba(20,20,25,0.9); border:1px solid #28c7ef; box-shadow:0 0 32px rgba(40, 199, 239,0.2); border-radius:16px; padding:32px; width:380px; text-align:center; }
  h1 { color:#28c7ef; letter-spacing:3px; font-size:20px; margin:0 0 8px; }
  p { color:#a1a1aa; font-size:13px; margin:0 0 24px; }
  button { width:100%; background:#169fdc; color:#fff; border:none; padding:12px; border-radius:10px; font-weight:600; cursor:pointer; margin-bottom:10px; }
  button:hover { background:#28c7ef; }
  .sec { background:#1f1f26; border:1px solid #3f1d24; }
  #status { margin-top:12px; font-size:13px; color:#63fffc; min-height:20px; }
</style>
</head>
<body>
  <div class="panel">
    <h1>J.A.R.V.I.S. // LOCKED</h1>
    <p>Biometric verification required to enter Tactical HUD.</p>
    <button onclick="runAuth('/api/auth/windows-hello', 'Waiting for Windows Hello / Fingerprint...')">Use Fingerprint / Windows Hello</button>
    <button onclick="runAuth('/api/auth/face/verify', 'Scanning face via webcam...')">Scan Face (OpenCV)</button>
    <button class="sec" onclick="enrollFace()">Enroll My Face</button>
    <div id="status"></div>
  </div>
<script>
async function runAuth(url, msg) {
  document.getElementById('status').textContent = msg;
  const res = await (await fetch(url, { method: 'POST' })).json();
  if (res.verified) {
    document.getElementById('status').textContent = 'Access granted. Opening HUD...';
    window.location.href = '/';
  } else {
    document.getElementById('status').textContent = res.detail || 'Authentication failed.';
  }
}
async function enrollFace() {
  document.getElementById('status').textContent = 'Look at the camera... capturing samples...';
  const res = await (await fetch('/api/auth/face/enroll', { method: 'POST' })).json();
  document.getElementById('status').textContent = res.status === 'ok'
    ? `Face enrolled (${res.samples} samples). You can now use Scan Face.`
    : (res.detail || 'Enrollment failed.');
}
</script>
</body>
</html>"""
