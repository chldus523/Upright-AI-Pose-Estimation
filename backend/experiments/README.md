# 앉은 자세의 몸통 방향 분류 실험

Carneros Prado, David 등(2024)의 [MultiPosture v1](https://doi.org/10.5281/zenodo.14230872)을
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)에 따라 사용했다.
원본 CSV에서 양 어깨와 골반의 좌표를 선택해 어깨 너비로 정규화한 특징 7개를 만들었다.
데이터 설명은 4,800프레임으로 기재하지만 실제 CSV는 참가자 13명, 4,794행이다.

Python 3.10 별도 환경에서 저장소 루트 기준으로 실행한다. 앱은 학습 패키지 없이 추론한다.

```sh
python -m pip install -r backend/experiments/requirements.txt
python backend/experiments/train_trunk.py
```

원본 파일은 backend/.cache/ml에 저장하고 Zenodo 체크섬을 확인한다.
각 회차에 참가자 한 명의 모든 프레임을 평가용으로 남긴다.
evaluation.json의 report는 13회 검증 예측을 합산한 결과이며 subject_accuracy는 개인별 정확도다.
혼동행렬은 행이 정답, 열이 예측이며 순서는 TLB(뒤), TLF(앞), TLL(왼쪽), TLR(오른쪽), TUP(직립)이다.

참가자별 검증 결과는 evaluation.json에 저장한다. 전체 자료로 다시 학습한
trunk_linear.json에는 표준화까지 포함한 선형 가중치와 절편이 있다.
모델은 train_trunk.features에 JOINTS 순서의 4×3 좌표를 전달한 결과를 사용한다.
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
git show d1aee08:backend/tracking.py > backend/.cache/old_tracking.py
git show d1aee08:backend/posture.py | sed 's/from tracking import/from old_tracking import/' > backend/.cache/previous_posture.py
PYTHONPATH=backend/.cache python backend/evaluate_views.py
```

프레임별 views.csv와 요약 views.json은 backend/.cache에 생성된다.
학습용 환경에서는 python backend/experiments/evaluate_fusion.py로 fusion.json을 재생성한다.
이는 모든 프레임에서 원래 목 안내가 선택됐다고 가정하고, 몸통 우선 전환이
TLF 라벨을 찾는지 검증한 조건부 실험이다. 기존 규칙은 전환이 없어 정밀도가 정의되지 않는다.
참가자별 교차검증에서 선형 모델의 조건부 F1은 0.913이었다.
시간은 특징 추출 이후 단일 행 분류에 든 시간이다. 웹캠과 실제 목 교정 효과는 별도 검증이 필요하다.

## 골반 미검출 시 부분 측정

같은 HuMoLs 영상 6개의 재실험 결과는 upper_body.json에 있다.
직전 방향 판정 버전(views.json)의 유효 프레임 207개에 정면 90개와 측면 3개가 추가됐다.
전체 측정 207개, 부분 측정 93개다. 두 파일의 after 항목끼리 비교한다.
측정 가능 여부를 평가한 실험이며 방향 오류와 거북목 오탐은 별도로 검증해야 한다.
현재 선형 분류기는 골반 특징이 필요하므로 부분 측정에는 사용하지 않는다.

## 방향 판정 보완 실험

direction.json은 d1aee08과 새 방식을 비교한다. 기존 6개에 HuMoLs 측면 21, 87, 88, 101을 추가했다.
동일한 영상 시간과 랜드마크를 사용했다. 전체 540프레임 중 방향 일치는 390개에서 420개로,
영상별 동일 가중치로는 50%에서 60%로 변했다. 개선은 88번 한 영상에 집중됐다.
기존 6개에서의 일치율은 80%로 동일하다. 이 자료를 보면서 경계 조건을 조정했으므로
독립 검증 성능이 아니다. 데이터셋의 촬영 방향과 어깨 회전 방향이 다를 수 있다.

## 세 방향 비교

three_views.json은 직전 두 방향 실험(direction.json)의 판정 코드와 세 방향 방식을 비교한다.
직전 두 방향 구현은 커밋되지 않았으므로 위 d1aee08 재실행 절차는 더 초기 버전과의 비교다.
HuMoLs 10개 영상 540프레임 중 정면 150개, 사선 90개(76·87·88번),
측면 300개로 판정했다. 영상 내 방향 전환은 없었고 유효 측정은 전후 모두 510개다.
정면·측면만 있는 원본 라벨과의 일치는 420개에서 390개로 줄었다.
사선 정답이 없으므로 이 수치로 세 방향 분류 정확도를 판단할 수 없다.
실험에서 검토한 자료로 경계값을 조정했으므로 독립 평가가 필요하다.

## 방향별 상체 특징 데이터

저장소 루트에서 백엔드 환경으로 실행한다. 학습 전용 라이브러리는 필요 없다.

```sh
python backend/build_views.py
python backend/build_views.py --download
python backend/build_views.py --extract
```

첫 명령은 MultiPosture 보강본만 만든다. 두 번째는 HuMoLs의 앉은 영상 56개를
추가로 내려받아 추출한다. 세 번째는 이미 받은 영상과 기존 추출 캐시를 사용한다.
특징이나 Full 모델을 변경하면 기존 .cache/ml/views/hum*.json을 별도 보관한 뒤 다시 추출한다.
산출물은 backend/.cache/ml/views에 있고 개수는 view_counts.json에도 기록했다.

- pose_features.py에 관절 순서, 월드 좌표 읽기, 몸통 특징 7개, 상체 특징 15개,
  몸통 회전각 및 머리 방향 계산을 모았다. 앱의 선형 분류기는 몸통 특징 7개를 사용한다.
- 상체 입력은 왼쪽·오른쪽 어깨, 왼쪽·오른쪽 귀, 코 순으로 각 XYZ다.
  양 어깨 중심을 빼고 3D 어깨 너비로 나눈다. 픽셀 좌표와 섞지 않는다.
- synthetic_*.npz는 위 출처의 MultiPosture v1(13명)을 수직축 주위로 회전한 파생본이다.
  원본 한 행을 방향별 한 번씩 사용한다. 난수 시드 42, 어깨 축 기준 절대각
  0~17°, 24~48°, 65~89° 범위에서 좌우를 섞는다. 가림이나 실제 카메라 오차를 재현하지 않는다.
  X와 columns만 모델 입력에 사용하고 trunk_label은 원본 몸통 라벨로 유지한다.
  source_row와 subject는 추적용이다. split은 참여자 1~9 학습, 10~11 검증, 12~13 테스트다.
  원본과 보강본을 독립 표본으로 세거나 다시 프레임 단위로 분할하지 않는다.
  이 분할은 이전 전체 자료 실험과 독립적인 신규 평가셋이 아니다.
- real_*.csv는 HuMoLs 원본 영상별 시작 구간에서 최대 30프레임을 추출했다.
  published_view는 원본의 이진 방향, review_view는 1초 표본을 육안으로 본 임시 분류,
  predicted_view는 현재 프로그램의 출력이다. 가려지거나 애매한 영상은 uncertain으로 분리했다.
  valid는 앱의 점수 산출 가능 여부다. usable은 valid이며 특징이 존재하는 행의 개수다.
  원본 몸통 방향과 화면 라벨은 다를 수 있다. 피험자 식별자가 검증되지 않아 인물 독립 평가에는 쓰지 않는다.
  모델 입력은 UPPER_FEATURES로 제한한다. 추정 결과와 메타데이터는 입력이나 정답으로 쓰지 않는다.
- 모든 데이터에는 거북목 심각도 정답이 없다. 특히 측면 실촬영 자료는 두 영상에 불과하다.
  현재 데이터는 특징 추출과 방향별 동작 점검용이며 임상적 성능을 추정할 수 없다.

## 측면 자료 및 라벨

저장소 루트에서 학습 환경으로 python backend/experiments/prepare_fhp.py를 실행하고
MediaPipe 환경으로 python backend/export_side.py를 실행한다. 원본과 파생 CSV는
backend/.cache/ml/fhp에만 저장한다. 두 출처의 행을 연결하지 않는다.

- [Rodríguez-Romero, Beatriz 및 Tunas-Maceiras, Isabel](https://doi.org/10.5281/zenodo.17550555),
  Forward Head Posture in individuals with and without chronic neck pain, CC BY 4.0.
  seated_cva.csv는 SPSS에서 앉은 자세의 두 평가자 각도만 추출하고 산술평균과 절대차를 추가했다.
  92명 모두 두 측정값이 있다. 목 통증 여부를 거북목 라벨로 변환하지 않는다.
- [COCO 2017](https://cocodataset.org/#download), Lin et al., Microsoft COCO, ECCV 2014.
  [주석 미러](https://huggingface.co/datasets/merve/coco), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
  원본 사진은 COCO 메타데이터상 [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/)만 선별했다.
  원본 Flickr URL, 이미지와 인물 주석 ID를 보존했다. 사진 재배포 전 원작자와 표시 조건을 확인한다.
- candidates.csv는 좌측 또는 우측 귀, 어깨, 골반, 무릎 등이 보이는 후보 107건이다.
  reviewed.csv는 육안으로 확인한 측면 또는 측면에 가까운 앉은 자세 32건이다.
  context는 단일 검토자의 보조 태그로, seated는 중립 자세를 보장하지 않는다.
  proxy_deg는 수평선 대비 귀와 어깨를 잇는 각도, signed_offset은 무릎 방향을
  전방으로 가정한 귀의 수평 변위 / 어깨와 골반의 수직 거리다. C7 실측값이 아니다.
  양쪽 값은 COCO 사람 주석에서 계산했고 fhp_grade는 독립 평가가 없어 공란이다.
- side_features.csv는 MediaPipe Full 결과를 결합한다. 코, 귀, 어깨의 최대 위치 오차가
  몸통 수직 길이의 30% 이하인 matched만 후보로 쓴다. 21건 일치, 10건 미검출, 1건 검토 필요.
  동일 사진의 인물은 분할을 공유한다. 공개 좌표에서 만든 대리 지표를 정답으로 사용해
  같은 좌표 기반 판정 정확도를 주장하지 않는다. 임상 각도와 영상이 짝지어진 자료가 필요하다.

### 수동 검토 라벨 기록

기존 파생 CSV를 라벨링할 때는 원본 파일을 보존하고 다음처럼 별도 검토본을 만든다.

```sh
python backend/experiments/review_fhp.py init \
  backend/.cache/ml/fhp/side_features.csv \
  backend/.cache/ml/fhp/side_features_review.csv
```

검토자는 `review_label`, `reviewer_id`, `review_note`만 채운다. 라벨은
`forward_head`, `head_down`, `head_turn`, `trunk_lean`, `normal`, `uncertain` 중 하나이며,
판단할 수 없는 행은 빈 라벨로 둔다. 이는 검토용 라벨이지 임상 진단 라벨이 아니다.
이미지 URL의 원 라이선스와 출처 열을 함께 유지한다. 검토본은 캐시 경로에 두며 커밋하지 않는다.

```sh
python backend/experiments/review_fhp.py validate \
  backend/.cache/ml/fhp/side_features_review.csv
```

검토 사례는 별도 분류기를 학습시키지 않고, 방향·측정 보류 사유별 기존 규칙 출력을
대조하는 데 사용한다. 독립 평가자 라벨과 임상 CVA가 없는 상태에서는 정확도 개선으로
해석하지 않는다.
