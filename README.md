# Upright AI

> **Real-time AI posture coaching** uses a webcam to analyze neck, shoulder, and upper-body posture and show scores, feedback, reports, and guides.

![Python](https://img.shields.io/badge/Python-3.13-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![MediaPipe](https://img.shields.io/badge/MediaPipe-Pose_Landmarker-FF6F00?logo=google&logoColor=white)
![jQuery](https://img.shields.io/badge/jQuery-3.7.1-0769AD?logo=jquery&logoColor=white)

## Dashboard Preview

![Upright AI dashboard demo with a posture illustration, sample metrics, session summary, and coaching history](docs/images/dashboard.png)

Select **데모 보기** (View demo) from the dashboard to explore sample data without a camera.

---

## Research & Publication

This project was presented at the **KAICTS 2026 Spring Conference** (Korea Artificial-Intelligence Convergence Technology Society) and received the **Outstanding Presentation Paper Award**.

> J. Choi, K. Kang, J. Son, S. Lee, "MediaPipe와 다각도 정량 지표를 활용한 실시간 AI 자세 교정 시스템 연구" (A Real-Time AI Posture Correction System Using MediaPipe and Multi-Angle Quantitative Metrics), *Proc. KAICTS 2026 Spring Conference*, May 30, 2026. (in Korean)

[![Presentation video](https://img.youtube.com/vi/OlMxZkg4apM/hqdefault.jpg)](https://youtu.be/OlMxZkg4apM)

**Results reported in the paper** (pilot test, 60 trials: 20 upright · 20 forward-head · 20 response-time)

| Method | Accuracy | False positive rate | Latency |
|---|---|---|---|
| CVA angle only | 70% | 20% | 668 ms |
| Without smoothing | 65% | 20% | 591 ms |
| **Proposed (combined metrics + smoothing)** | **80%** | **10%** | 814 ms |

The paper version combined the CVA angle with Z-axis head depth and the X-axis ear-to-shoulder ratio, and smoothed values with EMA (α = 0.55) and a 5-frame rolling mean. The code has since been extended with WebSocket streaming and personal baseline calibration.

This work was supported by the SW-Centered University Program of the Ministry of Science and ICT and IITP (2021-0-01393).

## Team

| Member | Role |
|---|---|
| **Kyungmin Kang** | Lead developer: backend (FastAPI, MediaPipe, scoring), frontend, ongoing refactoring |
| **Jeongyeon Choi** | Team lead: planning, clinical posture research and threshold rationale, API design guideline, paper (first author), conference presentation, presentation video script and narration |
| **Jieun Son** | Responsive layout and UI, experiment metric recording |
| **Seonghyeon Lee** | Angle calculation algorithm, posture classification logic, alert module |

---

## Table of Contents

- [Research & Publication](#research--publication)
- [Team](#team)
- [Architecture Overview](#architecture-overview)
- [Key Features](#key-features)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Quick Start](#quick-start)
  - [Windows](#windows)
  - [macOS](#macos)
- [API Reference](#api-reference)
- [Scoring](#scoring)
- [How to Use](#how-to-use)
- [Troubleshooting](#troubleshooting)
- [Evaluation Checklist](#evaluation-checklist)
- [Recommended Environment](#recommended-environment)
- [References](#references)

---

## Architecture Overview

```mermaid
flowchart TB
    camera["Webcam"]

    subgraph browser["Browser · HTML, CSS, JavaScript"]
        capture["Canvas frame capture<br/>JPEG encoding"]
        dashboard["Dashboard<br/>Skeleton overlay, score, feedback, audio alerts"]
        storage[("Browser localStorage<br/>Session history, events, checklist")]
        report["Report<br/>Chart.js posture trends"]
        guide["Guide<br/>Posture media, checklist, reminders"]
    end

    subgraph backend["Local backend · FastAPI / Uvicorn · port 8000"]
        ws["WebSocket /ws/analyze"]
        rest["POST /analyze"]
        health["GET /health"]
        decode["OpenCV image decoding"]
        pose["MediaPipe Pose Landmarker<br/>33 pose landmarks"]
        model["pose_landmarker_full.task"]
        scoring["posture.py + angle.py<br/>Posture metrics, score, status, feedback"]

        ws --> decode
        rest --> decode
        decode --> pose --> scoring
        model --> pose
    end

    camera -->|Video stream| capture
    capture -->|Binary JPEG| ws
    capture -.->|Single JPEG upload via API helper| rest
    dashboard -.->|Startup check| health
    scoring -->|JSON with metrics, feedback, and coordinates| dashboard
    dashboard -->|Save session history and events| storage
    storage -->|Read session history| report
    guide -->|Save checklist progress| storage
```

**Data flow**

1. Capture a webcam frame from the `<video>` element on a canvas and encode it as a binary JPEG.
2. Send frames over WebSocket on a 240 ms capture timer when the connection is ready and no frame is awaiting a response. The browser reconnects automatically if the connection drops.
3. Run MediaPipe inference, calculate angles, and return the score and feedback as JSON.
4. Update the score ring, status emoji, feedback panel, and event log.
5. Save eligible analysis results and events to browser localStorage during coaching. The Report page reads the saved results and plots them as a time series.

---

## Key Features

| Feature | Details |
|---------|---------|
| **Real-time posture analysis** | WebSocket streaming, a 240 ms capture interval, and a canvas skeleton overlay |
| **Three-component scoring** | Weighted neck alignment, shoulder tilt, and upper-body tilt scores |
| **Posture feedback** | A short summary on the score card and detailed guidance in the feedback panel |
| **Posture alerts** | An audible alert when critical posture is detected |
| **Session history** | The 12 most recent sessions saved to localStorage and a live event timeline |
| **Time-series reports** | Interactive Chart.js graphs with filters for today, the last five sessions, and all sessions |
| **Image and video guides** | Two posture comparison images and an embedded Korean-language YouTube stretching video |
| **Readiness checklist** | Four items with jQuery UI tooltips and a completion bar |
| **30-minute reminder** | A timed popup and a native browser notification when permission is granted |
| **Responsive layout** | Media query breakpoints at 1200 px, 900 px, 768 px, and 600 px |

---

## Technology Stack

### Backend

| Technology | Version | Role |
|------------|---------|------|
| Python | 3.13 | Runtime |
| FastAPI | 0.115+ | REST API and WebSocket server |
| Uvicorn | — | ASGI server |
| MediaPipe | — | Pose Landmarker with 33 landmarks |
| OpenCV | — | Image decoding and preprocessing |
| NumPy | — | Numerical operations |
| Pillow | — | Image handling |

### Frontend

| Technology | Version | Role |
|------------|---------|------|
| HTML5 / CSS3 | — | Markup and styling with Grid, Flexbox, and media queries |
| JavaScript | ES5+ | Application logic, WebSocket client, and DOM updates |
| jQuery | 3.7.1 | Event binding and DOM utilities |
| jQuery UI | 1.13.3 | Tooltip plugin |
| Chart.js | CDN | Posture trend charts |
| Web Audio API | Built into the browser | Posture alert sound |
| Notifications API | Built into the browser | Native reminders |
| localStorage | Built into the browser | Session, event, and checklist storage |

---

## Project Structure

```
upright/
├── backend/
│   ├── app.py                  # FastAPI routes for /analyze, /ws/analyze, and /health
│   ├── posture.py              # Posture scoring, classification, and feedback
│   ├── mediapipe_util.py        # MediaPipe Pose Landmarker setup and inference
│   ├── angle.py                # Neck, shoulder, and upper-body angle calculations
│   ├── main.py                 # Standalone OpenCV entry point for testing without a browser
│   └── requirements.txt
│
├── frontend/
│   ├── index.html              # Landing page with a live dashboard preview
│   ├── pages/
│   │   ├── dashboard.html      # Real-time posture dashboard
│   │   ├── report.html         # Posture score trends
│   │   └── guide.html          # Images, video, checklist, and reminder
│   ├── js/
│   │   ├── api.js              # Backend communication, WebSocket, and frame capture
│   │   ├── main.js             # UI logic, jQuery events, and state management
│   │   └── landing.js          # Landing page scroll animations and IntersectionObserver
│   ├── css/
│   │   ├── style.css           # Shared dashboard, report, and guide styles
│   │   └── landing.css         # Landing page styles
│   └── assets/
│       ├── audio/alert.mp3     # Posture alert sound
│       └── images/            # Posture comparison images
│
├── model_assets/
│   ├── pose_landmarker_lite.task   # Comparison model
│   └── pose_landmarker_full.task   # Default MediaPipe model
├── run.bat                     # Windows launcher
└── .venv/                      # Python virtual environment
```

---

## Quick Start

### Model File

The app uses the bundled `model_assets/pose_landmarker_full.task` file by default.
If `backend/model_assets/pose_landmarker_full.task` exists, the app uses that file first.

If you are updating an existing virtual environment, reinstall `backend/requirements.txt` using the manual installation command below. It includes Uvicorn's WebSocket dependencies.

---

### Windows

#### One-Click Launch

Run `run.bat` from the project root.

```bat
cd C:\path\to\upright
run.bat
```

> The launcher checks for Python, creates `.venv` and installs packages on first run, then starts the backend on port 8000 and the frontend on port 5500.

#### Manual Setup

```bat
:: Create the virtual environment and install dependencies
python -m venv .venv
.venv\Scripts\pip install -r backend\requirements.txt

:: Terminal 1 (backend)
cd backend
..\.venv\Scripts\python -m uvicorn app:app --reload --host 127.0.0.1 --port 8000

:: Terminal 2 (frontend, starting from the project root)
cd frontend
..\.venv\Scripts\python -m http.server 5500
```

---

### macOS

#### Create the Virtual Environment and Install Dependencies

```bash
cd /path/to/upright
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
```

#### Start the Backend (Terminal 1)

```bash
cd /path/to/upright/backend
../.venv/bin/python -m uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

#### Start the Frontend (Terminal 2)

```bash
cd /path/to/upright/frontend
../.venv/bin/python -m http.server 5500
```

---

### Open in a Browser

| Page | URL |
|------|-----|
| Landing page | `http://127.0.0.1:5500/` |
| Dashboard | `http://127.0.0.1:5500/pages/dashboard.html` |
| Report | `http://127.0.0.1:5500/pages/report.html` |
| Guide | `http://127.0.0.1:5500/pages/guide.html` |
| Backend health check | `http://127.0.0.1:8000/health` returns `{"status":"ok"}` |

> Open the app through `http://127.0.0.1:5500`. The webcam and WebSocket require the app to be served over HTTP on localhost.

---

## API Reference

### `GET /health`

Returns the server status.

```json
{"status": "ok"}
```

---

### `POST /analyze`

Analyzes posture in a single frame.

**Request format**

`multipart/form-data`

| Field | Type | Description |
|-------|------|-------------|
| `file` | JPEG Blob | Captured webcam frame |

**Example response**

The example translates the Korean feedback text into English.

```json
{
  "status": "Good",
  "total_score": 87,
  "neck_angle_deg": 12.4,
  "shoulder_tilt_deg": 2.1,
  "upper_body_tilt_deg": 3.8,
  "feedback_message": "Your posture is stable. Keep it up.",
  "has_pose": true,
  "visibility_ok": true,
  "tracking_score": 94,
  "view_mode": "front",
  "coordinates": {"nose": [320, 110, -0.27]}
}
```

---

### `WebSocket /ws/analyze`

Analyzes frames from a live stream.

The dashboard sends binary JPEG frames. The endpoint also accepts legacy JSON text messages with a JPEG data URL or Base64 string in the `image` field. Each connection uses its own MediaPipe VIDEO tracker. Responses include the analysis fields from `/analyze` and server decode, inference, and scoring timings in `timings_ms`. The browser logs JPEG encoding and round-trip time to the developer console. An invalid image returns an `error` field, and the client can send the next frame over the same connection.

---

## Scoring

| Status | Score range | Color | Feedback |
|--------|-------------|-------|----------|
| Good | 78–100 | Green | Guidance to maintain posture |
| Warning | 60–77 | Yellow | Alert sound and posture guidance |
| Critical | 0–59 | Red | Repeated alerts and a prompt to adjust posture |

The API also returns `correction_target` and `correction_message`. It ranks measurable neck, shoulder, and upper-body deviations by severity, then by their weighted impact on the score. The live dashboard displays a targeted action after the same correction remains relevant for 1.2 seconds. Baseline calibration restarts if the measured angles vary too much during sampling.

Live coaching additionally compares the measured angles with the saved baseline for the current camera view. A drop in neck angle of 8° or an increase in shoulder or trunk tilt of 4° or 5°, respectively, can trigger a warning even when the absolute score is good. The same deviation must persist for three seconds. A confirmed deviation uses 65% of the entry threshold for release, and audio alerts are at least 12 seconds apart. A tracking gap or view change restarts the timing. Calibration widens each personal margin slightly when stable samples are noisy, within caps of 2°, 1.5°, and 2° for neck, shoulder, and trunk. A side view can save neck and trunk baselines with an obscured shoulder. That shoulder is excluded from personal comparisons until a baseline can be measured. Live WebSocket neck grades and scores use the saved reference for the detected view. Front scoring uses the change in nose depth relative to the shoulder midpoint. Side scoring uses the drop in neck angle (first boundary at 8°) and increase in horizontal ear offset relative to torso height. The displayed measurements remain unadjusted. Still-image analysis and sessions without a reference use the default scoring rules.

The browser stores separate front, oblique and side references in local storage and resends them on connection. They are shared by anyone using that browser profile. Recalibrate after changing the user or camera position. Sampling requires at least six valid frames over three seconds. A gap over one second, lost tracking, a view change or excessive movement restarts collection. The initial spread limits for depth and side offset are 0.04 and 0.08 respectively. These are engineering defaults requiring validation with real users.

The score combines **neck alignment, shoulder imbalance, and upper-body tilt** using a weighted sum. Scores near 80 receive a small adjustment to keep the distribution stable for typical seated postures.

---

## How to Use

### Dashboard (`dashboard.html`)

The interface is in Korean. Button labels below are translated into English.

1. Click **Start posture coaching** and confirm in the webcam consent dialog.
2. Allow camera access when the browser prompts you.
3. On the first valid frame for a new view, use the two-second countdown to sit upright with your ears, shoulders and hips visible. Hold still for three seconds. Scores, alerts and recording of session entries pause during calibration.
4. Choose **Skip setup** to keep the existing settings for this session or **Set posture baseline** to repeat calibration. The dashboard displays the active view and angle differences.
5. Review recent analyses and the event timeline. Coaching audio begins after three seconds of sustained poor posture. Recovery requires two seconds within the recovery thresholds. Frames with insufficient tracking are excluded from alerts and report aggregation.
6. Use the **Mute alerts** button to silence audio coaching. This preference is saved in the browser.
7. Click **Stop** to turn off the camera and see the session summary with valid measurement time, warning time, and the area that needed the most adjustment. Saved analysis records are available on the Report page.

### Report (`report.html`)

- Filter the chart and accumulated warning duration by today, the last five analysis records, or all retained records.
- Toggle the score, neck, shoulder, and upper-body tilt series individually.
- Hover over the chart to see values and the main issue at each point.

### Guide (`guide.html`)

- Compare the good and poor posture images.
- Play the YouTube stretching video on the page.
- Hover over checklist items to see additional guidance.
- Select **Check again in 30 minutes** to set a popup reminder and a native browser notification.

---

## Troubleshooting

### Cannot Connect to the Backend

```bash
# Check backend health
curl http://127.0.0.1:8000/health

# Check whether port 8000 is in use on macOS
lsof -i :8000

# Check whether port 8000 is in use on Windows
netstat -ano | findstr :8000
```

Restart the backend if the health check fails.

---

### Missing `pose_landmarker_full.task`

Restore `model_assets/pose_landmarker_full.task` in the repository root and retry the analysis.

---

### Webcam Does Not Start

1. Open the dashboard at `http://127.0.0.1:5500/pages/dashboard.html`.
2. Select the camera icon in the browser address bar and choose **Allow**.
3. On macOS, check the browser's camera permission under **System Settings → Privacy & Security → Camera**.
4. Close any apps using the camera, such as Zoom, Google Meet, or Teams, and try again.

---

### Browser Console Log Prefixes

| Prefix | Meaning |
|--------|---------|
| `[Backend]` | Backend health check result |
| `[WS]` | WebSocket connections, disconnections, and errors |
| `[Camera]` | Camera initialization status |
| `[Session]` | Session start and stop |

---

### Standalone OpenCV Test

Use this command to verify backend inference without opening the browser.

```bash
cd /path/to/upright/backend
../.venv/bin/python main.py --camera-id 0 --width 1280 --height 720 --mode auto
# Press q or Esc to quit
```

---

## Evaluation Checklist

| # | Criterion | Implementation |
|---|-----------|----------------|
| 1 | CSS3 horizontal alignment | Flexbox with `justify-content: space-between` or `center` in the navigation, top bar, and button groups. Three-column Grid in the feature and metric sections. |
| 2 | CSS3 centering | `margin: 0 auto` for the landing wrapper and section headers. Flexbox centering in the brand mark and modals. `transform: translate(-50%, -50%)` for the guide play button. |
| 3 | CSS3 One True Layout | `display: grid`, `grid-template-columns: 260px minmax(0, 1fr)`, and `min-height: 100vh` give the sidebar and flexible main panel equal height. |
| 4 | CSS3 positioning | `position: absolute` for the webcam overlays. `position: fixed` for toasts, landing navigation, and modal backdrops. |
| 5 | Responsive web design | `<meta name="viewport">`, fluid type with `clamp()`, and four `@media` breakpoints at 1200 px, 900 px, 768 px, and 600 px. |
| 6 | JavaScript, objects, DOM, jQuery, and plugins | `main.js`, object literals in `reportState` and `STORAGE_KEYS`, direct DOM access through `document.querySelectorAll` and `classList`, jQuery 3.7.1 event handlers, and the jQuery UI 1.13.3 Tooltip plugin in `guide.html`. |
| 7 | Visual design | CSS custom properties in `:root`, linear and radial gradients, five keyframe animations, backdrop blur, hover transforms, and SVG graphics for the score ring and status emoji. |
| 8 | Audio and video (optional) | `<audio id="alert-audio">` for `alert.mp3`, `<video id="webcam-preview" autoplay muted>` for the webcam stream, and an `<iframe>` for the YouTube guide. |

---

## Recommended Environment

| Component | Recommendation |
|-----------|----------------|
| OS | macOS (Apple Silicon or Intel) or Windows 10/11 |
| Python | 3.13 or later |
| Browser | A recent version of Chrome or Safari |
| Hardware | Webcam required |

> The first run may take a few seconds while MediaPipe loads the model and creates caches. Use the Python interpreter in the project root's `.venv` when configuring your IDE.

---

## References

- Posture comparison images from the [Team Elysium blog](https://blog.teamelysium.kr/student_posture_imbalance2)
- MediaPipe Pose Landmarker documentation from [Google AI for Developers](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker)
- [jQuery UI Tooltip documentation](https://jqueryui.com/tooltip/)

### Camera direction and tracking diagnostics

Automatic mode estimates shoulder rotation from MediaPipe world X and Z coordinates.
The initial view is front up to 20°, oblique between 20° and 60°, and side
from 60°. Near a profile (50° or more initially), corroborating hip rotation,
image landmark depth or one-sided occlusion can select side earlier.
Streaming uses a 3° margin and five consecutive frames to switch. Missing
geometry holds the previous view for up to one second. Manual CLI modes include
`--mode oblique`.

The API returns `view_mode: oblique` for diagonal views. This requires a visible
nose, both shoulders and at least one usable ear/shoulder pair. The oblique
reference stores both z and angle. Neck score and grade blend the front depth
and ear/shoulder angle estimates. The angle weight increases from 20% to 80%
as shoulder rotation increases, with equal weights at 40°. These engineering
defaults require validation with labeled diagonal poses. The trunk classifier
remains front-only.

FHP grade changes require 1 s of sustained worsening or 1.5 s of recovery. Continuous
scores still update independently so the existing audio timer runs in parallel.

The API includes `view_angle_deg` (nullable) and `measurement_reason` (null when valid,
otherwise no_pose, ear, shoulder, hip, orientation or geometry). The dashboard shows
the corresponding feedback. See [offline results and limitations](backend/experiments/README.md).

### Upper-body fallback

Both image and streaming responses expose `measurement_mode`. In `full` mode the
required hip landmarks are visible. In `upper_body` mode the app scores available
components only. Front views use head depth and shoulder tilt. Side views use
the ear-to-shoulder angle alone. Trunk angle, trunk score, side forward ratio and
the hip-dependent ML prediction are null in this mode. No torso correction is issued.
If the neck cannot be measured, the mode is `unavailable`.

Partial calibration saves only observed measurements. A side reference can have a
null ratio. After hips return, the default ratio thresholds apply until recalibration.
Scores from different measurement modes cover different body regions.

### Head direction

The image and streaming APIs expose head_direction (neutral, down, left, right or
unknown), head_pitch_deg and head_yaw_deg. These are geometric estimates from
MediaPipe world landmarks, not gaze tracking. Pitch is the downward angle of the
ear-midpoint to nose vector. Yaw is the signed difference between ear and shoulder
axes in the horizontal plane. Positive yaw means the person's left for unmirrored
input. A turn of at least 32° takes precedence over pitch of at least 26°.
Streaming releases these states below 23° and 18° respectively.

During a detected turn or downward look, measurement_reason is head_left,
head_right or head_down. Scoring, calibration sampling, session recording and
alerts pause. Missing 3D geometry yields unknown and leaves normal posture
checks in place. These initial thresholds have not been validated on a labeled
head movement dataset. Camera height and occluded ears can affect the estimates.

[거북목 전용 특징 설계와 검증 범위](docs/fhp-features.md)
