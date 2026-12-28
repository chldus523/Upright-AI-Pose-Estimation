import logging
import os
import base64
import json
import time

os.environ.setdefault("MPLCONFIGDIR", ".cache/matplotlib")

import cv2
import numpy as np
from fastapi import FastAPI, File, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from mediapipe_util import create_pose_landmarker, default_model_path, detect_pose
from posture import MetricSmoother, analyze_landmarks, analyze_posture, parse_baselines

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("upright.api")

MAX_UPLOAD_BYTES = 10 * 1024 * 1024   # 10 MB per REST frame
MAX_WS_FRAME_BYTES = 10 * 1024 * 1024  # 10 MB per WebSocket frame

_CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()]

app = FastAPI(title="Upright Posture API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=_CORS_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/analyze")
async def analyze(file: UploadFile = File(...)):
    payload = await file.read()
    if len(payload) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image payload too large (max 10 MB).")
    result = await run_in_threadpool(analyze_upload, payload)
    logger.info("REST /analyze: has_pose=%s score=%s", result.get("has_pose"), result.get("total_score"))
    return result


@app.websocket("/ws/analyze")
async def analyze_websocket(websocket: WebSocket):
    await websocket.accept()
    smoother = MetricSmoother()
    baselines = {}
    client = websocket.client
    logger.info("WS 연결됨: %s", client)
    frame_count = 0
    landmarker = None
    timestamp_ms = 0

    try:
        while True:
            event = await websocket.receive()
            if event["type"] == "websocket.disconnect":
                break
            try:
                image_data = event.get("bytes")
                if image_data is not None and len(image_data) > MAX_WS_FRAME_BYTES:
                    raise ValueError("frame_too_large")
                if image_data is None:
                    message = read_text_message(event.get("text"))
                    if message.get("type") == "baseline":
                        baselines = parse_baselines(message.get("profiles"))
                        smoother.reset()
                        continue
                    image_data = message.get("image")
                if not image_data:
                    raise ValueError("empty_image_payload")
                if landmarker is None:
                    landmarker = await run_in_threadpool(create_pose_landmarker, str(default_model_path()))
                timestamp_ms = max(timestamp_ms + 1, time.monotonic_ns() // 1_000_000)
                result = await run_in_threadpool(analyze_stream_frame, image_data, smoother, landmarker, timestamp_ms, baselines)
                frame_count += 1
                if frame_count % 20 == 1:
                    logger.info("WS frame %s: %s", frame_count, result["timings_ms"])
                await websocket.send_json(result)
            except ValueError as exc:
                smoother.reset()
                logger.warning("WS 프레임 디코드 실패: %s", exc)
                await websocket.send_json({"error": str(exc)})
    except WebSocketDisconnect:
        pass
    finally:
        if landmarker is not None:
            await run_in_threadpool(landmarker.close)
        logger.info("WS 연결 종료: %s (총 %d 프레임)", client, frame_count)


def analyze_upload(payload: bytes):
    return analyze_posture(decode_image_bytes(payload))


def read_text_message(raw_message):
    try:
        message = json.loads(raw_message) if raw_message is not None else None
    except json.JSONDecodeError:
        raise ValueError("invalid_json") from None
    if not isinstance(message, dict):
        raise ValueError("invalid_json")
    image = message.get("image")
    if image is not None and not isinstance(image, str):
        raise ValueError("invalid_image_payload")
    return message


def analyze_stream_frame(image_data, smoother, landmarker, timestamp_ms, baselines=None):
    started = time.perf_counter()
    frame = decode_frame(image_data) if isinstance(image_data, bytes) else decode_base64_image(image_data)
    if frame is None:
        raise ValueError("invalid_image_data")
    decoded = time.perf_counter()
    landmarks = detect_pose(landmarker, frame, timestamp_ms)
    inferred = time.perf_counter()
    result = analyze_landmarks(frame, landmarks, smoother, baselines)
    result["timings_ms"] = {
        "decode": round((decoded - started) * 1000, 2),
        "inference": round((inferred - decoded) * 1000, 2),
        "scoring": round((time.perf_counter() - inferred) * 1000, 2),
    }
    return result


def decode_frame(payload: bytes):
    if not payload:
        return None
    try:
        return cv2.imdecode(np.frombuffer(payload, dtype=np.uint8), cv2.IMREAD_COLOR)
    except cv2.error:
        return None


def decode_image_bytes(payload: bytes):
    if not payload:
        raise HTTPException(status_code=400, detail="Empty image payload.")

    frame = decode_frame(payload)
    if frame is None:
        raise HTTPException(status_code=400, detail="Unsupported or invalid image data.")
    return frame


def decode_base64_image(image_data: str):
    if "," in image_data:
        image_data = image_data.split(",", 1)[1]

    try:
        payload = base64.b64decode(image_data, validate=True)
    except ValueError as exc:
        raise ValueError("invalid_base64_image") from exc

    frame = decode_frame(payload)
    if frame is None:
        raise ValueError("invalid_image_data")
    return frame
