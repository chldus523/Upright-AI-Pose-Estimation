(function () {
  "use strict";

  var koreanToEnglish = {
    "Upright AI 자세 코칭": "Upright AI | Posture coaching",
    "Upright AI 자세 리포트": "Upright AI | Posture report",
    "Upright AI 자세 가이드": "Upright AI | Posture guide",
    "실시간 자세 교정 모니터링": "Real-time posture coaching",
    "대시보드": "Dashboard", "실시간 자세 분석 화면": "Live posture analysis",
    "리포트": "Report", "점수 추이와 지표 분석": "Scores and posture trends",
    "가이드": "Guide", "올바른 자세 교정 안내": "Posture guidance",
    "최근 점수": "Latest score", "분석 대기": "Waiting for analysis", "세션 수": "Sessions",
    "준비도": "Readiness", "점": "pts", "자세 코칭": "Posture coaching",
    "웹캠으로 자세를 확인하고, 몸이 흐트러질 때 교정 안내를 받아보세요.": "Check your posture with your webcam and get a gentle cue when you drift.",
    "데모 보기": "View demo", "이번 세션 요약": "Session summary", "리포트 보기": "View report",
    "유효 측정 시간": "Measured time", "자세 경고 시간": "Time in warning", "가장 오래 흐트러진 부위": "Most persistent area",
    "카메라": "Camera", "머리부터 골반까지 화면에 들어오도록 앉아주세요.": "Sit so your head, shoulders, and hips are visible.",
    "책상에 바르게 앉은 자세 예시": "Example of an upright seated posture", "카메라 꺼짐": "Camera off",
    "시작하면 브라우저에서 카메라 권한을 요청합니다.": "Your browser will ask for camera access when you start.",
    "자세 교정 시작": "Start posture coaching", "종료": "Stop", "기준 자세 설정": "Set posture baseline",
    "경고음 음소거": "Mute posture alerts", "경고음 끄기": "Mute alerts", "최근 분석 시각": "Last analyzed",
    "자세 점수": "Posture score", "코칭을 시작하면 여기에 교정 안내가 표시됩니다.": "Coaching guidance will appear here when you start.",
    "자세 측정": "Measurements", "항목": "Measure", "현재": "Current", "기준 대비": "From baseline",
    "분석 기록": "Analysis history", "최근 측정과 주요 이벤트를 이 브라우저에서 확인할 수 있습니다.": "Review recent measurements and key events in this browser.",
    "히스토리 초기화": "Clear history", "최근 분석 기록": "Recent measurements", "저장된 분석 기록이 없습니다": "No saved measurements",
    "자세 분석을 시작하면 최근 12개의 분석 결과가 자동 저장됩니다.": "Your 12 most recent results are saved automatically during a session.",
    "코칭 이벤트": "Coaching events", "웹캠 활성화 안내": "Camera access", "웹캠을 켜기 전에 확인해주세요": "Before you turn on your camera",
    "자세 교정을 시작하면 브라우저에서 웹캠이 켜집니다. 주변 환경을 정리한 뒤 시작해주세요.": "Your webcam turns on when coaching starts. Make sure you are comfortable before you begin.",
    "웹캠 프레임은 자세 분석을 위해 실행 중인 백엔드에 전송됩니다. 영상은 저장되지 않으며, 분석 점수와 기록은 이 브라우저에 저장됩니다.": "Webcam frames are sent to the local analysis server. Video is not saved. Scores and session records stay in this browser.",
    "허용 버튼을 누른 뒤 브라우저 권한 창에서도 카메라 접근을 승인해야 웹캠이 켜집니다.": "After selecting Allow, approve camera access in your browser prompt.",
    "취소": "Cancel", "허용하고 시작": "Allow and start", "자세 교정 종료 안내": "End coaching",
    "실시간 자세 교정을 종료하시겠습니까?": "Would you like to end this coaching session?",
    "종료하면 웹캠 스트리밍과 실시간 자세 분석이 함께 중지됩니다. 이후에는 점수와 피드백이 더 이상 갱신되지 않습니다.": "Ending stops webcam streaming and live analysis. Scores and feedback will no longer update.",
    "작업을 마쳤거나 잠시 분석을 멈추려는 경우 종료를 진행하세요. 다시 시작할 때는 자세 교정 시작 버튼으로 동일한 흐름을 재개할 수 있습니다.": "Stop when you are finished or taking a break. Start posture coaching again to resume.",
    "종료를 선택하면 현재 브라우저에서만 웹캠이 꺼지며, 저장된 리포트 기록은 유지됩니다.": "Your webcam will stop in this browser. Saved report history will remain.",
    "계속 분석": "Keep analyzing", "종료하기": "End session",
    "자세 리포트": "Posture report", "시간대별 자세 점수와 상체 정렬 지표를 분석해 개선 추세를 확인할 수 있습니다.": "Review posture scores and upper-body alignment trends over time.",
    "자세 분석 리포트": "Posture report", "목 각도, 어깨 균형, 상체 기울기 변화를 시계열로 확인합니다.": "Track changes in neck angle, shoulder balance, and upper-body tilt.",
    "최근 코칭 세션": "Latest coaching session", "최근 분석 결과": "Latest score", "평균 점수": "Average score", "최저 점수": "Lowest score", "최고 점수": "Highest score",
    "자세 경고 지속 시간": "Time in posture warning", "분석 필터": "Report filters", "확인할 기간과 추이 그래프에 표시할 항목을 선택하세요.": "Choose a time range and metrics to display.",
    "저장 기록 없음": "No saved data", "기간": "Time range", "오늘": "Today", "최근 5회": "Last 5", "전체": "All time", "그래프 표시": "Show metrics",
    "점수": "Score", "목": "Neck", "어깨": "Shoulders", "상체": "Upper body", "자세 추이 그래프": "Posture trends",
    "종합 점수와 핵심 생체역학 지표를 함께 비교해 변화 흐름을 파악합니다.": "Compare your score with key posture measurements over time.",
    "선택한 기간에 분석 기록이 없습니다.": "There are no measurements for this time range.", "데모 대시보드 보기": "Open dashboard demo",
    "그래프를 불러올 수 없습니다. 측정값은 아래 기록에서 확인할 수 있어요.": "The chart could not load. You can still review the measurements below.",
    "최근 세션 요약": "Recent sessions", "대시보드에서 저장된 최근 분석 결과를 카드형으로 빠르게 검토합니다.": "Review recent saved posture sessions at a glance.",
    "저장된 세션이 없습니다": "No saved sessions", "대시보드에서 자세 분석을 실행하면 이 영역에 세션 카드가 생성됩니다.": "Start a posture session to see your saved sessions here.",
    "자세 가이드": "Posture guide", "모니터 높이, 어깨 정렬, 상체 중심을 기준으로 안정적인 자세를 유지하는 방법을 안내합니다.": "Practical ways to support comfortable screen height, shoulder alignment, and upper-body balance.",
    "자세 교정 가이드": "Posture guide", "올바른 목 정렬과 어깨 균형, 상체 중심 유지 방법을 단계별로 확인하세요.": "Explore simple steps for neck alignment, shoulder balance, and upper-body support.",
    "가이드 모드: ": "Guide mode: ", "가이드 모드:": "Guide mode:", "학습 안내": "Learning guide", "자세 교정 핵심 키워드": "Posture essentials",
    "턱 당기기": "Gentle chin tuck", "어깨 내리기": "Relax shoulders", "허리 곧게": "Sit tall", "모니터 높이 맞추기": "Screen at eye level",
    "자세 교정 이미지 가이드": "Seated posture examples", "비율이 유지된 원본 이미지를 기준으로 착석 자세를 확인하세요.": "Compare the seated positions in these reference images.",
    "틀린 앉기 자세 이미지": "Example of a slouched sitting position", "허리가 굽고 머리가 앞으로 쏠리는": "Rounded back and forward head", "잘못된 착석 자세": "Slouched sitting position",
    "바른 앉기 자세 이미지": "Example of a supported sitting position", "등받이에 밀착하고 발바닥을 바닥에 고정한": "Back supported and feet grounded", "올바른 착석 자세": "Supported sitting position",
    "유튜브 영상 가이드": "Video guide", "한국어 자세 교정 스트레칭 영상을 바로 재생할 수 있습니다.": "Play a guided posture and mobility video.", "자세 교정 스트레칭 영상 재생": "Play posture and mobility video",
    "자세 교정 영상 재생": "Play posture guide video", "자세 교정 스트레칭 한국어 영상 썸네일": "Posture and mobility video thumbnail", "한국어 유튜브 가이드": "Posture video guide", "유튜브에서 보기": "Watch on YouTube", "한국어 자세 스트레칭 YouTube 영상": "Posture and mobility video on YouTube",
    "올바른 자세 방법": "A few helpful cues", "턱을 살짝 당겨 목 정렬 유지": "Gently draw your chin back to support neck alignment", "어깨를 편안하게 내리고 긴장 완화": "Let your shoulders soften", "허리를 곧게 세우고 등받이에 밀착": "Sit tall with support from the chair", "모니터를 눈높이에 맞게 조정": "Bring your screen closer to eye level", "출처: 팀엘리시움 블로그 원문 보기": "Source: Read the Team Elysium article",
    "학습 체크리스트": "Posture checklist", "교정 포인트를 체크하며 올바른 자세 습관 형성 여부를 빠르게 점검할 수 있습니다.": "Check in with a few habits that support comfortable sitting.", "준비도 0점": "Readiness 0 pts",
    "화면 상단이 눈높이에 위치하면 고개를 아래로 꺾지 않아 목 굴곡이 줄어듭니다.": "Keeping the top of your screen near eye level may reduce how often you look down.",
    "화면 상단이 눈높이에 맞는다": "My screen is near eye level", "어깨 힘을 빼면 승모근 과긴장을 줄이고 거북목 패턴이 심해지는 것을 막습니다.": "Relaxing your shoulders can help reduce unnecessary tension.",
    "어깨에 힘이 과도하게 들어가지 않는다": "My shoulders feel relaxed", "몸통이 한쪽으로 기울면 허리와 어깨 보상 움직임이 생겨 자세 점수가 낮아집니다.": "Avoiding a sustained side lean can help your upper body feel more balanced.",
    "몸통이 한쪽으로 기울지 않는다": "I am not leaning to one side", "좋은 자세도 시간이 지나면 무너지므로 30분 주기 재점검이 습관 형성에 가장 효과적입니다.": "A brief posture check-in can be useful during longer sitting sessions.",
    "30분 단위로 자세를 다시 점검한다": "I take movement breaks regularly", "학습 준비도 안내": "About your checklist", "체크한 항목 수에 따라 현재 자세 준비도를 바로 확인할 수 있습니다.": "Your checklist gives you a quick snapshot of the habits you selected.",
    "30분 후 다시 점검": "Remind me in 30 minutes", "아직 설정된 리마인더가 없습니다.": "No reminder is set yet.", "자세 점검 시간입니다": "Time for a posture check-in", "30분이 지났습니다.": "Thirty minutes have passed.", "지금 자세를 다시 확인하고 교정해보세요.": "Take a moment to check in and move comfortably.", "확인했습니다": "Got it",
    "모니터 높이 정렬": "Set your screen at a comfortable height", "화면 상단이 눈높이에 오면 목 굴곡이 줄어들고 장시간 집중 시 피로 누적이 완만해집니다.": "A comfortable screen height can make looking down less frequent during focused work.",
    "어깨 긴장 완화": "Let your shoulders relax", "어깨 힘을 빼면 승모근 과긴장을 줄일 수 있고, 거북목 패턴이 같이 심해지는 것을 막는 데 도움이 됩니다.": "Relaxing your shoulders may reduce unnecessary tension around the neck and upper back.",
    "몸통 중심 유지": "Find a balanced upper-body position", "몸통이 한쪽으로 기울지 않으면 허리와 어깨 보상 움직임이 줄어들어 자세 점수 안정성이 높아집니다.": "A balanced position can help reduce sustained leaning.",
    "재점검 리듬 만들기": "Build in regular movement", "좋은 자세도 시간이 지나면 무너지기 쉬워서, 30분 주기 재점검이 실제 습관 형성에 가장 효과적입니다.": "Changing positions from time to time can help you avoid staying still for too long.",
    "양호": "Good", "주의": "Attention", "위험": "High", "아직 저장된 분석 결과가 없습니다": "No saved results yet", "자동 분석": "Live analysis", "대기 상태": "Waiting",
    "상체가 카메라 안에 충분히 들어오지 않아 정밀 분석이 어렵습니다. 어깨와 얼굴이 모두 프레임 안에 보이도록 의자 위치와 카메라 각도를 먼저 조정한 뒤 다시 자세를 잡아주세요.": "Your upper body is not fully visible. Adjust the camera or chair so your face and shoulders are in frame, then settle into a comfortable position.",
    "목 정렬이 크게 무너져 있습니다. 턱을 가볍게 뒤로 당기고 시선을 정면으로 올려 귀와 어깨가 수직선에 가까워지도록 다시 맞춰주세요. 지금처럼 고개가 앞으로 빠진 상태가 지속되면 목 앞쪽 긴장과 어깨 말림이 함께 심해질 수 있습니다.": "Your head appears far forward. Gently draw your chin back and bring your gaze forward. Let your shoulders relax as you find a comfortable position.",
    "목이 살짝 앞으로 나오기 시작했습니다. 모니터를 조금 더 눈높이에 가깝게 올리고, 턱을 미세하게 당겨 경추의 중립 위치를 회복해보세요.": "Your head is beginning to drift forward. Try bringing your screen closer to eye level and gently drawing your chin back.",
    "어깨 좌우 높이 차이가 분명하게 감지됩니다. 지배측 손에 힘이 과하게 들어가고 있지 않은지 확인하고, 양쪽 어깨를 아래로 내린 뒤 쇄골 라인이 수평에 가까워지도록 정렬해보세요.": "Your shoulders appear uneven. Let both shoulders relax and check whether one hand or arm is carrying extra tension.",
    "어깨 균형이 조금 흔들리고 있습니다. 마우스나 키보드를 잡는 손목과 어깨 힘을 한 번 풀고, 양쪽 팔꿈치 높이를 비슷하게 맞춰 좌우 비대칭이 커지지 않도록 해주세요.": "Your shoulder balance is shifting. Relax your hands and shoulders, then let both arms rest comfortably.",
    "상체가 앞으로 기울어진 폭이 큽니다. 허리를 과하게 젖히기보다 골반을 의자 중앙에 세우고 가슴을 부드럽게 열어 몸통 중심을 수직으로 다시 세워주세요.": "Your upper body is leaning forward. Sit comfortably over your hips and let your chest open without forcing your back.",
    "상체 중심이 조금 앞으로 쏠려 있습니다. 복부 힘을 살짝 유지한 채 명치를 위로 끌어올린다는 느낌으로 상체가 앞으로 무너지지 않게 다시 정렬해보세요.": "Your upper body is drifting forward. Find a balanced position over your hips without stiffening.",
    "현재 자세는 전반적으로 안정적입니다. 목, 어깨, 상체 중심이 비교적 고르게 유지되고 있으니 지금의 앉은 위치를 크게 바꾸지 말고 같은 정렬을 계속 유지하세요. 다만 좋은 자세도 시간이 지나면 쉽게 무너지므로 20~30분 간격으로 턱과 어깨 힘이 다시 들어가지는 않는지만 짧게 점검해주면 좋습니다.": "Your posture looks steady right now. Keep a comfortable position and remember to move or check in from time to time.",
    "큰 붕괴는 아니지만 자세 정렬이 서서히 흐트러지고 있습니다. 한 번에 전부 고치기보다 목, 어깨, 몸통 중심 순서로 한 항목씩 다시 맞추면 점수를 더 안정적으로 끌어올릴 수 있습니다.": "Your alignment is gradually shifting. Adjust one area at a time and keep the movement comfortable.",
    "현재 자세 부담이 크게 감지됩니다. 턱을 당기고, 어깨를 내리고, 몸통을 세우는 세 가지를 우선 순서대로 정리한 뒤 같은 자세를 10초 정도 유지해보세요.": "Your posture has shifted noticeably. Gently reset your head, shoulders, and upper body, then move naturally.",
    "상체가 화면에 충분히 보이도록 위치를 먼저 맞춰주세요.": "Adjust your position so your upper body is visible.", "자세가 매우 안정적입니다. 현재 정렬을 그대로 유지하세요.": "Your posture looks steady. Keep finding a comfortable position.",
    "전반적인 자세는 양호합니다. 목과 어깨 힘만 조금씩 풀어 현재 균형을 유지하세요.": "Your posture looks good. Let your neck and shoulders stay relaxed.", "상체 전방 기울기가 주요 원인입니다. 몸통을 세우고 시선을 정면으로 올려주세요.": "Your upper body is leaning forward. Sit comfortably upright and bring your gaze forward.",
    "어깨 좌우 균형이 무너지고 있습니다. 어깨를 내리고 높이를 다시 맞춰주세요.": "Your shoulders look uneven. Relax them and find a comfortable balance.", "목이 앞으로 나오고 있습니다. 턱을 당겨 귀와 어깨선을 다시 맞춰주세요.": "Your head is drifting forward. Gently draw your chin back.",
    "자세 편차가 감지됩니다. 무너진 한 지점을 먼저 바로잡아 점수를 안정화하세요.": "Your posture is shifting. Reset one area at a time.", "위험 자세가 감지되었습니다. 자세를 즉시 다시 정렬해주세요.": "A significant posture shift was detected. Take a moment to reset comfortably.",
    "경고음 켜기": "Turn alerts on", "경고음 끄기": "Mute alerts", "기준 자세보다 고개가 숙여졌어요. 시선을 조금 올리고 턱을 살짝 당겨보세요.": "Your head is lower than your baseline. Bring your gaze up and gently draw your chin back.",
    "기준 자세보다 어깨 높이 차이가 커졌어요. 양쪽 어깨에 힘을 빼보세요.": "Your shoulders are less level than your baseline. Let them relax.", "기준 자세보다 몸통이 더 기울었어요. 골반 위로 몸통을 다시 세워보세요.": "Your upper body is leaning more than your baseline. Find a balanced position over your hips.",
    "Upright AI 자세 교정 대시보드": "Upright AI | Posture dashboard",
    "자세 편차가 지속되는지 확인하고 있어요.": "Checking whether the shift continues.", "분 ": " min ", "초": " sec", "목 정렬": "Neck alignment", "어깨 균형": "Shoulder balance", "상체 기울기": "Upper-body tilt",
    "유효한 자세 측정 구간의 결과입니다.": "Based on valid measurement intervals.", "측정 시간을 계산할 만큼 자세가 기록되지 않았습니다.": "There is not enough valid posture data to calculate duration.",
    "자세 편차 지속 여부를 확인 중입니다": "Checking whether the posture shift continues", "자세 경고 없음": "No posture warning", "자세가 회복되었습니다": "Posture returned toward baseline", "개인 기준보다 자세가 흐트러졌어요": "Posture shifted from your baseline", "자세를 조정해주세요": "Adjust your position",
    "설정 건너뛰기": "Skip setup", "기준 자세를 설정하는 동안 점수와 알림을 잠시 멈춥니다.": "Scores and alerts pause while your baseline is set.", "정면": "Front", "사선": "Oblique", "측면": "Side",
    "How do you usually sit?": "평소 주로 어떻게 앉나요?", "Choose the position you spend the most time in.": "가장 오래 유지하는 자세를 선택해주세요.",
    "On a chair, feet on the floor": "의자에 앉아 발을 바닥에 둠", "On a chair, legs crossed": "의자에서 다리를 꼬아 앉음", "Cross-legged on the floor": "바닥에 양반다리로 앉음", "Reclined or leaning back": "기대거나 뒤로 기울여 앉음", "I change positions often": "자세를 자주 바꿈",
    "How long do you usually sit before moving?": "보통 얼마나 앉아 있다가 움직이나요?", "Think about a typical work or study session.": "평소 일하거나 공부할 때를 떠올려주세요.",
    "Less than 30 minutes": "30분 미만", "30–60 minutes": "30분~1시간", "1–2 hours": "1~2시간", "More than 2 hours": "2시간 이상",
    "How much neck, shoulder, or back discomfort have you had lately?": "최근 목·어깨·등 불편함은 어느 정도인가요?", "Your own sense of it is enough. This does not affect your posture score.": "본인이 느끼는 정도로 답해주세요. 자세 점수에는 반영되지 않습니다.", "None": "없음", "Severe": "심함", "How does your upper-body posture feel to you?": "스스로 느끼기에 상체 자세는 어떤가요?", "There is no right answer. Choose what feels closest.": "정답은 없습니다. 가장 가까운 답을 골라주세요.", "Mostly upright": "대체로 곧게 유지됨", "A little rounded": "조금 굽어 있음", "Quite rounded": "많이 굽어 있음", "Not sure": "잘 모르겠음",
    "QUESTION ": "질문 ", "BEFORE WE BEGIN": "측정 전 확인", "A MOMENT FOR YOU": "잠깐의 자세 확인", "Your answers stay": "답변은 이 브라우저에", "in this browser.": "보관됩니다.", "Continue": "계속", "Start posture check": "자세 측정 시작", "Back": "이전", "Skip for now": "건너뛰기", "Close questionnaire": "설문 닫기",
    "Open posture check": "자세 측정 열기", "Move with": "몸과 함께", "your body.": "편안하게 움직여요.", "Posture is more than a straight line. Notice the small shifts, find a little more ease, and make room for movement throughout your day.": "자세는 곧게 버티는 것만이 아닙니다. 작은 변화를 알아차리고 하루 중 몸을 편안하게 움직여보세요.",
    "Begin your check": "자세 확인 시작", "Explore the approach": "사용 방법 보기", "Start a posture check": "자세 측정 시작", "THE BODY, IN BALANCE": "몸의 균형", "LIVE POSTURE MODEL": "실시간 자세 모델", "IN MOTION": "움직이는 중", "cervical alignment": "목 정렬", "shoulder line": "어깨선", "Small shifts matter.": "작은 변화가 중요해요.", "Notice. Reset. Keep going.": "알아차리고, 편하게 조정해요.",
    "A GENTLER KIND OF FEEDBACK": "부드러운 자세 안내", "Good posture isn’t a pose.": "좋은 자세는 한 가지 모양이 아니에요.", "It’s the freedom to move.": "편안하게 움직일 여유예요.", "01 / NOTICE": "01 / 알아차리기", "02 / RESET": "02 / 조정하기", "03 / REFLECT": "03 / 돌아보기", "See your patterns": "자세 흐름 보기", "Get a gentle nudge": "부드러운 안내 받기", "Build awareness": "몸의 변화 알아차리기", "Your desk. Your rhythm.": "나의 책상, 나의 리듬", "Make a little space": "몸을 위한 여유를", "for your body.": "만들어보세요.", "Start a posture check": "자세 측정 시작", "Move well, one moment at a time.": "한 순간씩 편안하게 움직여요.", "Guide": "가이드", "Reports": "리포트", "실시간 대시보드": "Live dashboard",
    "POSTURE, IN MOTION": "움직이는 자세", "Our approach": "사용 방법", "Movement guide": "움직임 가이드", "Runs locally in your browser · No account needed": "브라우저에서 실행 · 계정 불필요",
    "Track head, shoulder and upper-body alignment while you work, right in your browser.": "브라우저에서 머리, 어깨, 상체 정렬을 확인해보세요.", "Personal calibration helps the guidance make sense for your body and your setup.": "개인별 기준 자세에 맞춰 내 몸과 환경에 맞는 안내를 제공합니다.", "Review your sessions and notice how small adjustments add up over time.": "측정 기록을 보며 작은 조정이 쌓이는 흐름을 확인해보세요."
  };

  var englishToKorean = {};
  Object.keys(koreanToEnglish).forEach(function (korean) {
    var english = koreanToEnglish[korean];
    if (englishToKorean[english] === undefined) englishToKorean[english] = korean;
  });

  var language = "en";
  try { language = sessionStorage.getItem("upright-language-session-v2") === "ko" ? "ko" : "en"; } catch (error) { language = "en"; }

  function translation(value) {
    var trimmed = value.trim();
    var result = language === "en" ? koreanToEnglish[trimmed] : englishToKorean[trimmed];
    if (language === "en" && !result) {
      var points = trimmed.match(/^(?:(점수|준비도)\s*)?(\d+)점$/);
      if (points) result = (points[1] === "준비도" ? "Readiness " : points[1] === "점수" ? "Score " : "") + points[2] + " pts";
      if (!result && trimmed.indexOf("다음 재점검: ") === 0) result = "Next check-in: " + trimmed.slice("다음 재점검: ".length);
      if (!result && trimmed.indexOf("분석 시각 ") === 0) result = "Analyzed at " + trimmed.slice("분석 시각 ".length);
      if (!result && trimmed.indexOf("데모 · ") === 0) result = "Demo · " + trimmed.slice("데모 · ".length);
    }
    if (!result) return null;
    var start = value.match(/^\s*/)[0];
    var end = value.match(/\s*$/)[0];
    return start + result + end;
  }

  function applyText(node) {
    if (!node.nodeValue || !node.nodeValue.trim()) return;
    if (node.__uprightOriginal === undefined) node.__uprightOriginal = node.nodeValue;
    var original = node.__uprightOriginal;
    var mapped = translation(original);
    var target = mapped !== null ? mapped : language === "ko" && node.__uprightTranslated !== undefined ? node.__uprightOriginal : node.nodeValue;
    if (node.nodeValue !== target) node.nodeValue = target;
    if (mapped !== null) node.__uprightTranslated = mapped;
  }

  function applyAttributes(element) {
    ["title", "aria-label", "alt", "placeholder"].forEach(function (name) {
      if (!element.hasAttribute(name)) return;
      var property = "__uprightOriginal_" + name;
      if (element[property] === undefined) element[property] = element.getAttribute(name);
      var mapped = translation(element[property]);
      if (mapped !== null) element.setAttribute(name, mapped);
      else if (language === "ko") element.setAttribute(name, element[property]);
    });
  }

  function applyTree(root) {
    if (root.nodeType === Node.TEXT_NODE) { applyText(root); return; }
    if (root.nodeType === Node.ELEMENT_NODE) applyAttributes(root);
    var walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) applyText(walker.currentNode);
    if (root.querySelectorAll) root.querySelectorAll("[title],[aria-label],[alt],[placeholder]").forEach(applyAttributes);
  }

  function updateToggleButtons() {
    document.querySelectorAll(".language-toggle").forEach(function (button) {
      button.textContent = language === "en" ? "한국어" : "English";
      button.setAttribute("aria-label", language === "en" ? "Switch language to Korean" : "영어로 전환");
      button.setAttribute("aria-pressed", String(language === "ko"));
    });
  }

  function setLanguage(next) {
    language = next;
    document.documentElement.lang = language;
    if (document.title) {
      if (document.__uprightOriginalTitle === undefined) document.__uprightOriginalTitle = document.title;
      document.title = translation(document.__uprightOriginalTitle) || document.__uprightOriginalTitle;
    }
    try { sessionStorage.setItem("upright-language-session-v2", language); } catch (error) { /* Storage can be unavailable in private browsing. */ }
    applyTree(document.body);
    updateToggleButtons();
  }

  document.querySelectorAll(".language-toggle").forEach(function (button) {
    button.addEventListener("click", function () { setLanguage(language === "en" ? "ko" : "en"); });
  });
  applyTree(document.body);
  if (document.title) {
    document.__uprightOriginalTitle = document.title;
    document.title = translation(document.title) || document.title;
  }
  updateToggleButtons();

  var observer = new MutationObserver(function (records) {
    records.forEach(function (record) {
      if (record.type === "characterData") applyText(record.target);
      record.addedNodes.forEach(function (node) { applyTree(node); });
    });
  });
  observer.observe(document.body, { subtree: true, childList: true, characterData: true });
})();
