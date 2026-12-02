import logging
import os
import base64
import json
import time

os.environ.setdefault("MPLCONFIGDIR", ".cache/matplotlib")

import cv2
import numpy as np
from fastapi import FastAPI, File, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool

from posture import MetricSmoother, analyze_posture

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("upright.api")

app = FastAPI(title="Upright Posture API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/analyze")
async def analyze(file: UploadFile = File(...)):
    payload = await file.read()
    result = await run_in_threadpool(analyze_upload, payload)
    logger.info("REST /analyze: has_pose=%s score=%s", result.get("has_pose"), result.get("total_score"))
    return result


@app.websocket("/ws/analyze")
async def analyze_websocket(websocket: WebSocket):
    await websocket.accept()
    smoother = MetricSmoother()
    client = websocket.client
    logger.info("WS 연결됨: %s", client)
    frame_count = 0

    try:
        while True:
            event = await websocket.receive()
            if event["type"] == "websocket.disconnect":
                break
            raw_message = event.get("text")
            if raw_message is None:
                await websocket.send_json({"error": "invalid_json"})
                continue
            try:
                message = json.loads(raw_message)
            except json.JSONDecodeError:
                await websocket.send_json({"error": "invalid_json"})
                continue
            image_data = message.get("image") if isinstance(message, dict) else None
            if image_data is None or image_data == "":
                await websocket.send_json({"error": "empty_image_payload"})
                continue
            if not isinstance(image_data, str):
                await websocket.send_json({"error": "invalid_image_payload"})
                continue

            try:
                t0 = time.perf_counter()
                result = await run_in_threadpool(analyze_stream_frame, image_data, smoother)
                elapsed_ms = int((time.perf_counter() - t0) * 1000)
                frame_count += 1
                if frame_count % 20 == 1:
                    logger.info(
                        "WS 프레임 #%d: has_pose=%s score=%s (%dms)",
                        frame_count, result.get("has_pose"), result.get("total_score"), elapsed_ms,
                    )
                await websocket.send_json(result)
            except ValueError as exc:
                logger.warning("WS 프레임 디코드 실패: %s", exc)
                await websocket.send_json({"error": str(exc)})
    except WebSocketDisconnect:
        pass
    finally:
        logger.info("WS 연결 종료: %s (총 %d 프레임)", client, frame_count)


def analyze_upload(payload: bytes):
    return analyze_posture(decode_image_bytes(payload))


def analyze_stream_frame(image_data: str, smoother: MetricSmoother):
    return analyze_posture(decode_base64_image(image_data), smoother=smoother)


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
