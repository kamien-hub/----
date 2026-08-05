import streamlit as st
import os
import sys
import datetime

# 인코딩 충돌 방지 패치
sys.stdout.reconfigure(encoding='utf-8')
os.environ["PYTHONIOENCODING"] = "utf-8"
import codecs
codecs.register(lambda name: codecs.lookup('utf-8') if name == 'cp949' else None)

from duckduckgo_search import DDGS
from google import genai
from groq import Groq

# 1. 페이지 대문 설정
st.set_page_config(page_title="AI searcher", page_icon="🔍", layout="centered")

st.title("AI 실시간 검색기")
st.write("이 AI는 검색 및 정리용이며, 검색 외의 대화가 불가합니다.")
st.write("AI특성 상 100% 정확하지 않을 수 있습니다. 중요한 정보는 반드시 추가 확인하세요.")
st.write("또한, 전문적인 법률/의료/재무 조언을 제공하지 않습니다. 결과는 참고용으로만 활용하세요.")
st.write("만족도 조사 링크: https://forms.gle/rCUBqfrriF9puQNy5")
st.markdown("---")

# 2. 듀얼 API 키 설정
GEMINI_KEY = st.secrets["GEMINI_KEY"]
GROQ_KEY = st.secrets["GROQ_KEY"]

gemini_client = genai.Client(api_key=GEMINI_KEY)
groq_client = Groq(api_key=GROQ_KEY)

# 최신 글로벌 오픈소스 모델 ID 적용 [1]
GROQ_MODEL = "openai/gpt-oss-120b"

# [메모리 주머니 설정]
if "rooms_data" not in st.session_state:
    st.session_state["rooms_data"] = {
        "room_1": {"title": "첫 번째 대화방", "history": []}
    }
if "current_room" not in st.session_state:
    st.session_state["current_room"] = "room_1"

# 3. 왼쪽 사이드바 설정 (방 이동 및 이름 수정)
with st.sidebar:
    st.header("💬 대화 목록")
    if st.button("➕ 새 대화 시작하기", use_container_width=True):
        new_room_id = f"room_{len(st.session_state['rooms_data']) + 1}"
        st.session_state["rooms_data"][new_room_id] = {
            "title": f"새 대화방 {len(st.session_state['rooms_data']) + 1}",
            "history": []
        }
        st.session_state["current_room"] = new_room_id
        st.rerun()

    st.write("대화 목록은 임시 저장되며, 사이트 닫기 또는 새로고침 시 초기화됩니다.")
    st.markdown("---")
    room_ids = list(st.session_state["rooms_data"].keys())
    current_index = room_ids.index(st.session_state["current_room"])
    
    selected_room_id = st.radio(
        "방을 선택하세요:", options=room_ids, 
        format_func=lambda x: st.session_state["rooms_data"][x]["title"],
        index=current_index, key="room_selector"
    )
    if selected_room_id != st.session_state["current_room"]:
        st.session_state["current_room"] = selected_room_id
        st.rerun()
    
    st.markdown("---")
    st.subheader("✏️ 현재 방 이름 수정")
    active_room_data = st.session_state["rooms_data"][st.session_state["current_room"]]
    new_title = st.text_input("새로운 방 제목 입력:", value=active_room_data["title"], key=f"input_{st.session_state['current_room']}")
    if st.button("💾 이름 적용", use_container_width=True):
        if new_title.strip() != "":
            st.session_state["rooms_data"][st.session_state["current_room"]]["title"] = new_title
            st.rerun()

    st.markdown("---")
    st.write("사용자가 많거나 질문을 많이 할 시, 오류가 날 수 있습니다.")

active_room = st.session_state["rooms_data"][st.session_state["current_room"]]

# 과거 대화 기록 렌더링
for chat in active_room["history"]:
    with st.chat_message(chat["role"]):
        st.write(chat["content"])
        if "links" in chat and chat["links"]:
            for idx, link in enumerate(chat["links"]):
                st.page_link(link["url"], label=f" [{idx+1}] {link['title']}", icon="📰")

# 4. 대화창 영역
if query := st.chat_input(f"[{active_room['title']}]에서 무엇이든 물어보세요!"):
    active_room["history"].append({"role": "user", "content": query})
    with st.chat_message("user"):
        st.write(query)
        
    with st.chat_message("assistant"):
        with st.spinner("질문 분석 및 인터넷 실시간 검색 중..."):
            
            search_text = ""
            search_links = []
            
            now = datetime.datetime.now()
            current_date_str = now.strftime("%Y년 %m월 %d일")

            # [1단계 - 키워드 정제]: 백업 엔진으로 검색 키워드 추출 (리스트 규격 에러 예외 처리 완비)
            try:
                keyword_res = groq_client.chat.completions.create(
                    model=GROQ_MODEL,
                    messages=[{"role": "user", "content": f"사용자 질문: '{query}'. 이 질문의 답변을 구글에서 찾기 위해 입력할 핵심 검색 키워드 1~2개만 단어로 출력해줘. 아무 설명도 하지 말고 단어만 딱 적어."}],
                )
                # 🌟 [규격 에러 패치]: 데이터가 리스트로 넘어오든 객체로 넘어오든 유연하게 텍스트를 검열.
                if isinstance(keyword_res, list):
                    raw_keyword = keyword_res[0].get('message', {}).get('content', query)
                else:
                    raw_keyword = keyword_res.choices[0].message.content
                search_keyword = raw_keyword.strip().replace("'", "").replace('"', "")
            except:
                search_keyword = query
            
            # DuckDuckGo 통합 검색 수행
            try:
                with DDGS() as ddgs:
                    results = ddgs.text(search_keyword, max_results=3)
                    for i, r in enumerate(results):
                        title = r.get('title', '제목 없음')
                        body = r.get('body', '내용 없음')
                        href = r.get('href', '#')
                        
                        clean_title = "".join(c for c in title if c.isalnum() or c.isspace() or c in ['.', ',', '-', '_'])
                        clean_body = "".join(c for c in body if c.isalnum() or c.isspace() or c in ['.', ',', '-', '_'])
                        
                        search_text += f"출처: {clean_title}\n내용: {clean_body}\n\n"
                        search_links.append({"title": title, "url": href})
            except Exception as e:
                search_text = "실시간 인터넷 검색에 실패했습니다."

            # 분석용 프롬프트 생성
            prompt_context = f"""
            너는 사용자가 과제나 조사를 할 때 실시간 인터넷 검색 결과를 바탕으로 팩트체크하여 보고서 형태로 요약해 주는 똑똑한 AI 조수야.
            오늘의 실제 날짜는 {current_date_str} 이야.

            [수행 지침]
            1. 제공된 [실시간 인터넷 검색 결과]를 철저히 분석하여 사용자의 질문인 '{query}'에 대해 신뢰할 수 있게 답변해 줘.
            2. 검색 결과에 구체적인 수치 정보(기온 숫자, 통계 수치, 날짜 등)가 있다면 누락하지 말고 본문에 무조건 명확하게 포함해서 표나 텍스트로 적어줘.
            3. 현재 날짜 맥락에 맞지 않는 엉뚱한 노이즈 데이터는 팩트체크 과정에서 배제해 줘.
            답변 마지막에 링크는 따로 달지 마.

            [실시간 인터넷 검색 결과]
            {search_text}
            """
            safe_prompt = str(prompt_context).encode('utf-8', 'ignore').decode('utf-8')

            # [2단계 - 하이브리드 자동 우회 가동]
            ai_reply = ""
            
            try:
                # 1. 제미나이가 가동 가능하면 먼저 가동.
                response = gemini_client.models.generate_content(
                    model='gemini-3.6-flash',
                    contents=safe_prompt,
                )
                ai_reply = response.text
                st.success("AI가 분석을 완료했습니다!")
            except Exception as gemini_error:
                # 2. 제미나이가 초과하면 Groq 가동.
                try:
                    response = groq_client.chat.completions.create(
                        model=GROQ_MODEL,
                        messages=[{"role": "user", "content": safe_prompt}],
                    )
                    # 🌟 [규격 에러 패치]: 최종 답변 출력부 리스트 충돌 오류 우회 완료
                    if isinstance(response, list):
                        ai_reply = response[0].get('message', {}).get('content', '데이터 분석 오류가 발생했습니다.')
                    else:
                        ai_reply = response.choices[0].message.content
                        
                    st.warning("구글 Gemini 한도 초과 감지, Groq 최신 백업 엔진으로 자동 전환되어 분석을 완료했습니다!")
                except Exception as final_error:
                    st.error(f"모든 AI 엔진 통신 실패: {final_error}")

            # 최종 답변 화면 출력
            if ai_reply:
                st.write(ai_reply)
                
                if search_links:
                    st.markdown("### 참고 출처 링크")
                    for idx, link in enumerate(search_links):
                        st.page_link(link["url"], label=f" [{idx+1}] {link['title']}", icon="📰")
                
                active_room["history"].append({"role": "assistant", "content": ai_reply, "links": search_links})
