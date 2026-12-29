# 앉은 자세의 몸통 방향 분류 실험

Carneros Prado, David 등(2024)의 [MultiPosture v1](https://doi.org/10.5281/zenodo.14230872)을
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)에 따라 사용했다.
원본 CSV에서 양 어깨와 골반의 좌표를 선택해 어깨 너비로 정규화한 특징 7개를 만들었다.
데이터 설명은 4,800프레임으로 기재하지만 실제 CSV는 참가자 13명, 4,794행이다.

Python 3.10 별도 환경에서 저장소 루트 기준으로 실행한다. macOS에서 XGBoost는 libomp가 필요하다.

```sh
python -m pip install -r backend/experiments/requirements.txt
python backend/experiments/train_trunk.py
```

원본 파일은 backend/.cache/ml에 저장하고 Zenodo 체크섬을 확인한다.
각 회차에 참가자 한 명의 모든 프레임을 평가용으로 남긴다.
evaluation.json의 report는 13회 검증 예측을 합산한 결과이며 subject_accuracy는 개인별 정확도다.
혼동행렬은 행이 정답, 열이 예측이며 순서는 TLB(뒤), TLF(앞), TLL(왼쪽), TLR(오른쪽), TUP(직립)이다.

검증 뒤 전체 자료로 다시 학습한 두 모델을 저장한다.
trunk_linear.json은 표준화까지 포함한 선형 가중치와 절편이다.
trunk_xgb.ubj는 XGBClassifier.load_model로 불러온다.
두 모델 모두 train_trunk.features에 JOINTS 순서의 4×3 좌표를 전달한 결과를 사용한다.
원본은 MediaPipe Heavy 기반이다. 앱에서 가공한 픽셀 좌표를 그대로 입력하면 안 된다.
Full 모델의 좌표계와 실제 웹캠 환경에서 별도 검증이 필요하다.
몸통 방향만 학습했으므로 거북목 유무나 심각도는 추정할 수 없다.

## 실시간 코칭 연동

앱은 NumPy와 trunk_linear.json으로 추론한다. 학습용 패키지 설치는 필요 없다.
정면 측정이 가능하고 양 어깨의 좌우 간격이 깊이 차이보다 클 때
MediaPipe pose_world_landmarks의 어깨와 골반 좌표를 사용한다.
학습과 앱에서 같은 features 함수를 호출한다.

기존 우선 교정 대상이 목이고 TLF의 소프트맥스 값이 0.90 이상이면
교정 대상을 몸통으로 바꾸고 상체를 세운 뒤 목 위치를 확인하도록 안내한다.
0.90은 초기 설정값으로 실제 정확도를 나타내지 않는다.
목 등급, 점수, 개인 기준값에는 영향을 주지 않는다.
측면, 측정 불가, 모델 누락, 좌표 누락 시 기존 규칙을 유지한다.
API의 trunk_label, trunk_confidence는 분류 결과와 점수이며
trunk_first는 분류 결과에 따라 안내를 바꿨는지 나타낸다.

## 공개 영상 검증

[HuMoLs](https://homepages.inf.ed.ac.uk/rbf/HUMOLS/) 자료를 사용했다.
Longfei Chen, Subramanian Ramamoorthy, Robert B Fisher. OPPH: A Vision-Based Operator for Measuring Body Movements for Personal Healthcare. Proc. ECCV workshop/ACVR, 2024.
얼굴이 익명화된 정지 자세 영상으로, 거북목 정답은 없다.

정면 7·8·16과 측면 13·76·86의 처음 10초를 너비 640으로 분석했다.
Full의 같은 추론 결과로 b996961과 변경 후 코드를 비교했다.
방향 일치율은 프레임 기준 90/300에서 240/300, 영상별 동일 가중치로는
50%에서 66.7%가 됐다. 13번 영상만 150프레임으로 다른 영상의 5배다.
이 영상에서 유효 연속 프레임의 등급 변경이 12회에서 1회로 감소했다.
방향 판정과 시간 필터를 함께 변경했으므로 개별 효과는 알 수 없다.
76·86은 측면을 정면으로 분류했고 정면 90프레임은 모두 골반 조건을 충족하지 못했다.
유효 프레임은 전후 모두 207/300이다. views.json에 영상별 결과가 있다.

원본을 backend/.cache/hum7.mp4 같은 이름으로 저장한 뒤 저장소 루트에서 실행한다.

```sh
git show b996961:backend/posture.py > backend/.cache/previous_posture.py
PYTHONPATH=backend/.cache python backend/evaluate_views.py
```

프레임별 views.csv와 요약 views.json은 backend/.cache에 생성된다.
학습용 환경에서는 python backend/experiments/evaluate_fusion.py로 fusion.json을 재생성한다.
이는 모든 프레임에서 원래 목 안내가 선택됐다고 가정하고, 몸통 우선 전환이
TLF 라벨을 찾는지 검증한 조건부 실험이다. 기존 규칙은 전환이 없어 정밀도가 정의되지 않는다.
참가자별 교차검증에서 선형 모델 F1은 0.913, XGBoost는 0.991이다.
시간은 특징 추출 이후 단일 행 분류에 든 시간이다. 웹캠과 실제 목 교정 효과는 별도 검증이 필요하다.

## 골반 미검출 시 부분 측정

같은 HuMoLs 영상 6개의 재실험 결과는 upper_body.json에 있다.
직전 방향 판정 버전(views.json)의 유효 프레임 207개에 정면 90개와 측면 3개가 추가됐다.
전체 측정 207개, 부분 측정 93개다. 두 파일의 after 항목끼리 비교한다.
측정 가능 여부를 평가한 실험이며 방향 오류와 거북목 오탐은 별도로 검증해야 한다.
현재 XGBoost와 선형 모델 모두 골반 특징이 필요하므로 부분 측정에는 사용하지 않는다.
