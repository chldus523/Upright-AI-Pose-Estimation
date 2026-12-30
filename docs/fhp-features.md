# 거북목 전용 특징 설계 · fhp-v1

목표는 머리가 몸통보다 앞으로 나온 정도를 고개 숙임, 좌우 회전, 몸통 전체의 기울기와 구분하는 것이다. [구현](../backend/experiments/fhp.py)은 실험용 측정값을 제공한다. 기존 등급과 경보는 그대로 유지한다.

## 연구 근거와 적용 범위

- [PLOS ONE 2026, 측면 키포인트 기반 분류](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0362855)에서 어깨 기준 각도 4개와 수직 거리 3개를 참고했다. 해당 청소년 표본의 모델에서는 눈–어깨 각도의 SHAP 기여도가 가장 컸다. 여기서는 좌우 양쪽을 지원하고 거리 단위를 얼굴 크기에 맞췄다. 연구의 중요도 순위나 임계값을 전용하지 않았다.
- [한국정보기술학회 2026, MediaPipe 기반 분석](https://doi.org/10.14801/jkiit.2026.24.6.283)의 양쪽 귀와 어깨 중심을 참고했다. 이 구현은 어깨축을 기준으로 전방 성분에 부호를 부여한다. 어깨점은 C7, 귀점은 이주와 다르므로 임상 두개척추각(CVA)으로 해석할 수 없다.
- [Scientific Reports 2026, 전방 이동과 목 굴곡](https://www.nature.com/articles/s41598-026-70648-6)을 참고해 전방 변위와 숙임을 별도 변수로 유지한다. [PLOS ONE 2025, 컴퓨터 사용 자세](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0326431)의 시청 거리는 화면 위치 정보가 없어 추정하지 않는다.
- [웹캠 얼굴 면적 변화 연구 초록](https://doi.org/10.12965/jer.2653200.600)을 참고해 개인 기준 대비 변화를 포함했다. 얼굴 면적이나 연속 프레임 조건은 이번 특징에 포함하지 않았다.

## 계산 규약

[MediaPipe Pose](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker)의 월드 좌표에서 양 어깨 중심을 S, 귀 중심을 E, 골반 중심을 H로 둔다. 왼쪽 어깨에서 오른쪽 어깨 좌표를 뺀 벡터를 (x,y,z)로 두고 W=hypot(x,z), 전방 단위벡터 f=(z,0,−x)/W로 계산한다. 벡터 v의 전방 성분은 F(v)=v·f/W, 높이는 U(v)=−v.y/W, 기울기는 A(v)=atan2(F(v),U(v))의 도 단위 값이다. 높이가 0 이하이면 기울기를 보류한다.

|특징|계산과 용도|
|---|---|
|ear_forward_sw, nose_forward_sw|F(E−S), F(코−S). 머리 중심과 코의 전방 변위|
|ear_height_sw, neck_pitch_deg|U(E−S), A(E−S). 목 높이와 수직 기준 기울기|
|torso_pitch_deg, neck_relative_deg|A(S−H), A(E−S)−A(S−H). 골반이 보일 때 몸통 기울기 분리|
|nose_shoulder_deg, eye_shoulder_deg, ear_shoulder_deg|사선·측면에서 각각 어깨보다 높은 점의 atan2(높이, 수평 거리). 수평 기준 각도|
|ear_nose_deg|어깨에서 귀와 코로 향하는 두 벡터 사이의 각|
|nose_height_face, eye_height_face, ear_height_face|각 점의 어깨 대비 높이를 코–귀 거리 d로 나눈 값|
|ear_forward_face|(귀 x−어깨 x) × sign(코 x−귀 x) / d. 좌우 반전 대응|
|depth_delta, angle_drop_deg|개인 기준값에서 현재의 기존 코 깊이 지표와 목 각도를 각각 뺀 값. 깊이는 영상 랜드마크 단위이며 월드 거리와 혼합하지 않는다|

영상 특징은 어깨 보정과 평활화 전의 픽셀 좌표와 같은 쪽 눈·귀·어깨를 사용한다. W가 0.1m 미만이면 월드 특징을 보류한다. d가 5px 미만이거나 코–귀 수평 거리가 d의 25% 미만이면 얼굴 크기 기반 비율을 보류한다. 이 값들은 수치 불안정을 피하기 위한 초기 설정이다. 얼굴 회전은 d를 바꾸고 가려진 귀는 월드 추정치를 흔들 수 있다.

## GitHub 조사 범위

2026년 이후 업데이트된 forward head posture 및 MediaPipe 관련 검색 결과와 연관 저장소를 선별했다. 전체 검색 결과를 망라하지 않는다.

- [posture-tracker 소스](https://github.com/pmagnomuller/posture-tracker/blob/main/src/posture.ts)에서 어깨 너비 정규화, 귀와 어깨의 깊이 차이, 캘리브레이션을 확인했다. 카메라 기준 깊이에 따른 방향 의존성을 줄이기 위해 몸 기준 전방 투영을 설계했다.
- README에서 [목 각도 변화](https://github.com/kong33/forward_head_posture_detect_application), [측면 보정과 경보 지연](https://github.com/Sathwik-11/Bad_Posture_Detection), [코와 어깨선 높이](https://github.com/Abdul-Qahir-Jalali/PostureGuard---Real-Time-Forward-Head-Posture-Detection), [등과 목 각도 분리](https://github.com/JasonServito/ergonomic-pose-monitor)를 비교했다.
- 추가 README 검토 대상은 [neck-guard](https://github.com/FBKmai/neck-guard), [position-detection](https://github.com/ezcat207/position-detection), [Ergonomics coach](https://github.com/Srijanchauhan24/Ergonomics-coach-posture-detection), [Posture-detection](https://github.com/Aniketh-goud5/Posture-detection)이다. 저장소별 성능을 재현하지는 않았다.

## 데이터 계약과 검증

REST와 WebSocket의 `fhp_features`는 version, side, values를 제공한다. 실시간 판정 보류 시 객체는 null이다. 일부 좌표나 개인 기준이 없으면 해당 값만 null로 둔다. CSV 열에는 fhp_ 접두사를 붙인다. 오프라인 측면 추출에서는 숙임·회전 사례도 보류 사유와 함께 기록한다. 보류를 정상 라벨로 바꾸지 않는다.

COCO 검토 32건 중 좌표 일치 21건, 포즈 누락 10건, 재확인 1건이었다. 일치한 21건 중 숙임 보류 11건을 포함해 14개 비개인화 특징은 각각 21건, 개인화 특징은 각각 0건이었다. 정지 사진에는 초기 자세가 없다. 이 결과는 추출 가능성만 보여 준다.

다음 실험에서는 동일 사진에 독립적으로 표시한 C7·이주 기준 각도 또는 전문가 라벨을 확보한다. [Zenodo의 앉은 자세 및 선 자세 자료](https://zenodo.org/records/17550555)는 대응 사진이 없어 개별 사진에 붙이지 않는다. 귀–어깨로 만든 proxy_deg를 정답으로 쓰면 입력에서 정답이 유출된다.

사람별로 학습·평가를 분리하고 같은 평가 표본에서 기존 규칙, 상체 월드 특징, 측면 특징 추가, 개인화 추가 순으로 비교한다. 골반이 있는 경우에만 몸통 보정 효과를 따로 비교한다. 방향별 F1과 재현율, 숙임·회전·몸통 기울임의 오탐률, 판정 보류율을 함께 보고한다. 기존 등급과 보류 사유는 평가용으로만 유지한다.
