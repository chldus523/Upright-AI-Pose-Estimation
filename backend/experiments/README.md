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
