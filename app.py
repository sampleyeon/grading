from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

from grading import DB_PATH, filter_students, grade_distribution, initialize_database

st.set_page_config(page_title="STAT2030 성적 조회", page_icon="📊", layout="wide")


def fetch_grades(db_path: Path = DB_PATH) -> pd.DataFrame:
    with sqlite3.connect(db_path) as conn:
        return pd.read_sql_query("SELECT * FROM grades", conn)


def reset_lookup() -> None:
    st.session_state.lookup_result = None
    st.session_state.lookup_error = ""
    st.session_state.sid_input = ""
    st.session_state.name_input = ""
    st.rerun()


initialize_database()
st.title("STAT2030 성적 조회")
st.caption("성적 분포를 확인하고 학번과 이름으로 개인 성적을 조회할 수 있습니다.")

df = fetch_grades()
if df.empty:
    st.info("아직 조회할 성적 데이터가 없습니다. data/scr.csv에 원본 파일을 넣고 앱을 다시 실행하세요.")
else:
    left, right = st.columns(2)
    with left:
        distribution = grade_distribution(df["grade"])
        st.subheader("등급별 분포")
        st.bar_chart(distribution.set_index("grade_label")[["count"]])
    with right:
        st.subheader("총점 분포")
        st.bar_chart(df["total"].value_counts(bins=10, sort=False).rename_axis("총점 구간"))

    st.divider()
    st.subheader("개별 성적 조회")
    if "lookup_result" not in st.session_state:
        st.session_state.lookup_result = None
    if "lookup_error" not in st.session_state:
        st.session_state.lookup_error = ""

    with st.form("lookup_form"):
        c1, c2, c3 = st.columns([2, 2, 1])
        with c1:
            sid = st.text_input("학번", key="sid_input")
        with c2:
            name = st.text_input("이름", key="name_input")
        with c3:
            st.write("")
            st.write("")
            submitted = st.form_submit_button("조회", use_container_width=True)

    if submitted:
        match = filter_students(df, sid=sid, name=name)
        if match.empty:
            st.session_state.lookup_result = None
            st.session_state.lookup_error = (
                "학번 또는 이름을 입력해 주세요."
                if not sid.strip() and not name.strip()
                else "일치하는 학생을 찾을 수 없습니다. 입력 내용을 확인해 주세요."
            )
        else:
            st.session_state.lookup_result = match.to_dict(orient="records")
            st.session_state.lookup_error = ""

    if st.session_state.lookup_error:
        st.error(st.session_state.lookup_error)

    result = st.session_state.lookup_result
    if result:
        st.success("성적 조회가 완료되었습니다.")
        display = pd.DataFrame(result).rename(columns={
            "sid": "학번", "name": "이름", "mid": "중간", "fin": "기말",
            "att": "출석", "hw": "과제", "total": "총점", "rank": "순위",
            "grade": "등급",
        })
        st.dataframe(
            display[["학번", "이름", "중간", "기말", "출석", "과제", "총점", "순위", "등급"]],
            hide_index=True,
            use_container_width=True,
        )
        messages = {
            "A": "훌륭한 성과예요! 꾸준한 노력이 빛났습니다. 지금의 좋은 흐름을 이어가며 다음 목표에도 도전해 보세요.",
            "B": "좋은 결과를 만들었어요! 지금까지의 노력을 바탕으로, 조금씩 보완하면 더 큰 성장을 이룰 수 있습니다.",
            "C": "끝까지 해낸 점이 소중한 출발이에요. 부족했던 부분을 차근차근 살펴보고 다음 기회에 한 걸음 더 나아가 봅시다.",
            "F": "이번 결과가 여러분의 가능성을 정하는 것은 아니에요. 잠시 숨을 고르고, 작은 목표부터 다시 시작해 봐요. 응원합니다!",
        }
        if len(result) == 1:
            st.info(messages.get(str(result[0]["grade"]), "앞으로의 성장을 응원합니다!"))
        if st.button("조회 완료", type="primary"):
            reset_lookup()
