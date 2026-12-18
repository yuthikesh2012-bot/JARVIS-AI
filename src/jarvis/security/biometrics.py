import subprocess
from pathlib import Path
from typing import Any, Dict

BIOMETRICS_DIR = Path("data/biometrics")
FACE_MODEL_PATH = BIOMETRICS_DIR / "face_model.yml"

_WIN_HELLO_PS = """
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = $null
foreach ($m in [System.WindowsRuntimeSystemExtensions].GetMethods()) {
    if ($m.Name -eq 'AsTask' -and $m.GetParameters().Count -eq 1 -and $m.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1') {
        $asTaskGeneric = $m
        break
    }
}
Function Await($WinRtTask, $ResultType) {
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $null = $netTask.Wait(-1)
    return $netTask.Result
}
$null = [Windows.Security.Credentials.UI.UserConsentVerifier,Windows.Security.Credentials.UI,ContentType=WindowsRuntime]
$op = [Windows.Security.Credentials.UI.UserConsentVerifier]::RequestVerificationAsync("__REASON__")
$res = Await $op ([Windows.Security.Credentials.UI.UserConsentVerificationResult])
Write-Output $res.ToString()
"""


def verify_windows_hello(reason: str = "Authenticate to unlock J.A.R.V.I.S.") -> Dict[str, Any]:
    """Trigger native Windows Hello (Fingerprint / IR Face / PIN) via WinRT."""
    safe_reason = reason.replace('"', "'")
    ps_script = _WIN_HELLO_PS.replace("__REASON__", safe_reason)
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=60,
        )
        result = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else "Error"
        return {
            "verified": result == "Verified",
            "method": "windows_hello",
            "result": result,
            "detail": proc.stderr.strip() if result != "Verified" else "Authenticated via Windows Hello",
        }
    except Exception as exc:
        return {"verified": False, "method": "windows_hello", "result": "Error", "detail": str(exc)}


def enroll_face(samples: int = 15, camera_index: int = 0) -> Dict[str, Any]:
    """Capture face samples from the webcam and train the local LBPH recognizer."""
    import cv2
    import numpy as np

    BIOMETRICS_DIR.mkdir(parents=True, exist_ok=True)
    cascade_path = str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml")
    detector = cv2.CascadeClassifier(cascade_path)
    cap = cv2.VideoCapture(camera_index)
    if not cap.isOpened():
        return {"status": "error", "detail": "Unable to access webcam."}

    faces, labels = [], []
    attempts = 0
    try:
        while len(faces) < samples and attempts < samples * 12:
            ok, frame = cap.read()
            attempts += 1
            if not ok:
                continue
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            detected = detector.detectMultiScale(gray, scaleFactor=1.2, minNeighbors=5, minSize=(80, 80))
            for (x, y, w, h) in detected:
                roi = cv2.resize(gray[y : y + h, x : x + w], (200, 200))
                faces.append(roi)
                labels.append(1)
                break
    finally:
        cap.release()

    if len(faces) < 5:
        return {"status": "error", "detail": f"Only captured {len(faces)} face frames. Ensure good lighting."}

    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.train(faces, np.array(labels))
    recognizer.write(str(FACE_MODEL_PATH))
    return {"status": "ok", "samples": len(faces), "model_path": str(FACE_MODEL_PATH)}


def verify_face(confidence_threshold: float = 65.0, camera_index: int = 0) -> Dict[str, Any]:
    """Verify the user's face against the locally enrolled LBPH model."""
    import cv2

    if not FACE_MODEL_PATH.exists():
        return {"verified": False, "method": "face_id", "detail": "No face enrolled yet. Run Enroll Face first."}

    cascade_path = str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml")
    detector = cv2.CascadeClassifier(cascade_path)
    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.read(str(FACE_MODEL_PATH))

    cap = cv2.VideoCapture(camera_index)
    if not cap.isOpened():
        return {"verified": False, "method": "face_id", "detail": "Unable to access webcam."}

    best_confidence = 999.0
    try:
        for _ in range(30):
            ok, frame = cap.read()
            if not ok:
                continue
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            detected = detector.detectMultiScale(gray, scaleFactor=1.2, minNeighbors=5, minSize=(80, 80))
            for (x, y, w, h) in detected:
                roi = cv2.resize(gray[y : y + h, x : x + w], (200, 200))
                _, confidence = recognizer.predict(roi)
                if confidence < best_confidence:
                    best_confidence = float(confidence)
                if confidence <= confidence_threshold:
                    return {
                        "verified": True,
                        "method": "face_id",
                        "confidence": round(best_confidence, 2),
                        "detail": "Face recognized.",
                    }
    finally:
        cap.release()

    return {
        "verified": False,
        "method": "face_id",
        "confidence": round(best_confidence, 2),
        "detail": "Face not recognized or no face detected.",
    }
