from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from dxa_engine import (
    CRITERIA_LIBRARY,
    EVALUATION_EFFECTIVE_DATE,
    EXAM_STANDARD_EFFECTIVE_DATE,
    EXCLUSION_REASONS,
    HIP_LABELS,
    MEDICATION_STANDARD_EFFECTIVE_DATE,
    OFFICIAL_SOURCES,
    SPINE_LABELS,
    analyze_dxa,
    followup_exam_review,
    initial_exam_review,
    medication_review,
    search_criteria,
)


st.set_page_config(
    page_title="DXA Review Desk | 골밀도 심사 보조",
    page_icon="🩻",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    :root {
        --canvas: #f4f7f4;
        --ink: #102d2b;
        --muted: #58716c;
        --accent: #086b62;
        --accent-2: #d57d43;
        --line: #d9e3de;
        --panel: #ffffff;
    }
    .stApp { background: var(--canvas); color: var(--ink); }
    .block-container { padding-top: 2.0rem; max-width: 1520px; }
    h1, h2, h3 { color: var(--ink); letter-spacing: -0.04em; }
    div[data-testid="stForm"], div[data-testid="stExpander"] {
        background: var(--panel);
        border: 1px solid var(--line);
        border-radius: 18px;
        padding: .25rem .5rem;
    }
    div[data-testid="stMetric"] {
        background: #f8fbfa;
        border: 1px solid var(--line);
        border-radius: 14px;
        padding: .7rem .9rem;
    }
    .masthead {
        border-radius: 24px;
        padding: 1.6rem 2rem 1.4rem;
        margin-bottom: 1rem;
        color: #f6fbf9;
        background: linear-gradient(108deg, #123b39 0%, #086b62 62%, #249488 100%);
    }
    .masthead .overline {
        font-size: .8rem; font-weight: 700; letter-spacing: .16em; opacity: .8;
    }
    .masthead h1 {
        color: #ffffff; margin: .45rem 0 .35rem; font-size: 2.15rem;
    }
    .masthead p { margin: 0; opacity: .9; max-width: 850px; }
    .section-label {
        margin: .7rem 0 .6rem;
        color: var(--accent);
        letter-spacing: .10em;
        font-size: .74rem;
        font-weight: 800;
    }
    .result-card {
        background: #ffffff;
        border: 1px solid var(--line);
        border-left: 5px solid var(--accent);
        border-radius: 14px;
        padding: .9rem 1rem;
        margin: .55rem 0;
    }
    .result-card strong { color: var(--accent); }
    .policy-card {
        background: #ffffff; border: 1px solid var(--line); border-radius: 15px;
        padding: .85rem 1rem; margin-bottom: .7rem;
    }
    .policy-card .tag {
        background: #e6f2ee; color: var(--accent); border-radius: 100px;
        display: inline-block; padding: .18rem .55rem; font-size: .76rem; font-weight: 700;
    }
    .policy-card h4 { margin: .55rem 0 .4rem; color: var(--ink); }
    .policy-card p { color: #344c47; margin: 0 0 .55rem; line-height: 1.55; font-size: .91rem; }
    .policy-card small { color: var(--muted); }
    .tiny-note { color: var(--muted); font-size: .82rem; line-height: 1.5; }
    .stButton > button[kind="primary"], .stFormSubmitButton > button {
        border-radius: 11px; border: 0; background: var(--accent); color: white;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def parse_score(value: str) -> float | None:
    clean = value.strip()
    if not clean:
        return None
    try:
        score = float(clean)
    except ValueError:
        return None
    return score if -8.0 <= score <= 8.0 else None


def score_field(label: str, key: str, placeholder: str = "-2.5") -> float | None:
    return parse_score(st.text_input(label, placeholder=placeholder, key=key))


def status_box(status: str, title: str, details: tuple[str, ...]) -> None:
    text = "<br>".join(details)
    st.markdown(
        f'<div class="result-card"><strong>{status}</strong> | {title}<br>'
        f'<span class="tiny-note">{text}</span></div>',
        unsafe_allow_html=True,
    )


st.markdown(
    """
    <div class="masthead">
        <div class="overline">DXA REVIEW DESK</div>
        <h1>골밀도 심사 보조 워크벤치</h1>
        <p>중심골 결과를 구조화하여 해석하고, 해당 상황에 연결되는 급여기준을 빠르게 찾아보는 내부 검토용 화면입니다.</p>
    </div>
    """,
    unsafe_allow_html=True,
)
st.info(
    "본 화면의 'AI 보조판정'은 공고·고시에 근거한 규칙형 검토 결과이며 최종 진단, 처방 또는 청구 결정을 대신하지 않습니다. "
    "환자 식별정보는 입력하지 마십시오."
)

analysis_col, policy_col = st.columns([1.04, 0.96], gap="large")

with analysis_col:
    st.markdown('<div class="section-label">01 / 검사결과 분석</div>', unsafe_allow_html=True)
    st.subheader("DXA 중심골 결과 입력")
    st.caption(f"평가 로직 기준일: {EVALUATION_EFFECTIVE_DATE} | HIRA 공고 제2025-132호")

    with st.form("dxa_form"):
        header_a, header_b = st.columns([1.0, 1.0])
        with header_a:
            score_type = st.radio(
                "입력 점수 유형",
                ["T-score (성인 급여 검토)", "Z-score (참고 해석)"],
                horizontal=True,
            )
        with header_b:
            exam_date = st.date_input("검사일", value=date.today())

        st.markdown("##### 요추 (Lumbar spine)")
        st.caption("평가 가능한 L1-L4 평균을 산출합니다. 배제 시 근거를 선택하세요.")
        spine_scores: dict[str, float | None] = {}
        spine_exclusions: dict[str, str] = {}
        for vertebra in SPINE_LABELS:
            cell_a, cell_b = st.columns([0.42, 0.58])
            with cell_a:
                spine_scores[vertebra] = score_field(f"{vertebra} 점수", f"score_{vertebra}")
            with cell_b:
                spine_exclusions[vertebra] = st.selectbox(
                    f"{vertebra} 평가 여부",
                    EXCLUSION_REASONS,
                    key=f"exclude_{vertebra}",
                    label_visibility="visible",
                )

        st.markdown("##### 대퇴골 (Hip)")
        hip_cols = st.columns(2)
        hip_scores: dict[str, float | None] = {}
        with hip_cols[0]:
            hip_scores["right_total"] = score_field("우측 Total hip", "right_total")
            hip_scores["right_neck"] = score_field("우측 Femur neck", "right_neck")
        with hip_cols[1]:
            hip_scores["left_total"] = score_field("좌측 Total hip", "left_total")
            hip_scores["left_neck"] = score_field("좌측 Femur neck", "left_neck")

        fracture_for_drug = st.checkbox("영상 등에서 인정 가능한 골다공증성 골절이 확인됨")
        analyze_clicked = st.form_submit_button("AI 보조판정 생성", type="primary", use_container_width=True)

    if analyze_clicked:
        result = analyze_dxa(
            spine_scores=spine_scores,
            exclusion_reasons=spine_exclusions,
            hip_scores=hip_scores,
            use_z_score=score_type.startswith("Z-score"),
        )
        st.session_state["latest_result"] = result
        st.session_state["fracture_for_drug"] = fracture_for_drug
        st.session_state["exam_date"] = exam_date

    result = st.session_state.get("latest_result")
    if result:
        st.divider()
        st.markdown('<div class="section-label">AI 보조판정 결과</div>', unsafe_allow_html=True)
        metric_a, metric_b, metric_c = st.columns(3)
        metric_a.metric("요추 평균", f"{result.spine_average:.2f}" if result.spine_average is not None else "-")
        metric_b.metric("대퇴 최저치", f"{result.hip_lowest:.2f}" if result.hip_lowest is not None else "-")
        metric_c.metric("최종 기준값", f"{result.reference_score:.2f}" if result.reference_score is not None else "-")
        status_box(result.classification, result.reference_site or "사용 가능 부위 없음", (result.rationale,))

        rows = []
        if result.spine_average is not None:
            rows.append({"평가 부위": f"요추 평균 ({', '.join(result.spine_used)})", "결과": result.spine_average, "사용": result.reference_site.startswith("요추") if result.reference_site else False})
        if result.hip_lowest is not None:
            rows.append({"평가 부위": result.hip_site, "결과": result.hip_lowest, "사용": result.reference_site == result.hip_site})
        if rows:
            st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
        if result.review_flags:
            for flag in result.review_flags:
                st.warning(flag)
        st.markdown("##### 약제 급여 시작 기준 연결 검토")
        for message in medication_review(
            result.reference_score if not score_type.startswith("Z-score") else None,
            st.session_state.get("fracture_for_drug", False),
        ):
            st.write(f"- {message}")

with policy_col:
    st.markdown('<div class="section-label">02 / 급여기준 검색</div>', unsafe_allow_html=True)
    st.subheader("적용 기준 탐색")
    st.caption(
        f"검사 기준 {EXAM_STANDARD_EFFECTIVE_DATE} 시행 | 약제 일반원칙 {MEDICATION_STANDARD_EFFECTIVE_DATE} 시행"
    )
    eligibility_tab, search_tab, sources_tab = st.tabs(["개별 적용 검토", "기준 검색", "공식 출처"])

    with eligibility_tab:
        review_kind = st.radio("검토 유형", ["진단 시 검사", "추적검사"], horizontal=True)
        if review_kind == "진단 시 검사":
            with st.form("initial_coverage"):
                basic_a, basic_b = st.columns(2)
                with basic_a:
                    age = st.number_input("연령", min_value=0, max_value=120, value=66, step=1)
                with basic_b:
                    sex = st.selectbox("성별", ["여성", "남성"])
                postmenopausal = st.checkbox("폐경 후 여성")
                indications = st.multiselect(
                    "적응증 또는 고위험요소",
                    [
                        "고위험요소",
                        "1년 이상 무월경",
                        "비외상성 골절",
                        "골다공증 유발 질환",
                        "골다공증 유발 약물",
                        "기타 의학적 필요",
                    ],
                    help="고위험요소: BMI < 18.5, 비외상성 골절 과거력/가족력, 수술로 인한 폐경 또는 40세 이전 자연 폐경",
                )
                initial_submit = st.form_submit_button("진단 검사 기준 검토", use_container_width=True)
            if initial_submit:
                review = initial_exam_review(int(age), sex, indications, postmenopausal)
                st.session_state["coverage_review"] = review
        else:
            with st.form("followup_coverage"):
                date_a, date_b = st.columns(2)
                with date_a:
                    previous_exam = st.date_input("종전 검사일", value=date(date.today().year - 1, date.today().month, date.today().day))
                with date_b:
                    planned_exam = st.date_input("예정 검사일", value=date.today())
                previous_status = st.selectbox("종전 결과", ["정상골밀도", "골감소증/골다공증", "T-score -3 이하"])
                special_case = st.selectbox("특례 확인", ["해당 없음", "스테로이드/부갑상선 치료", "임신·수유 연관 골절 의심"])
                first_year = st.checkbox("치료 또는 특례 적용 첫 1년", value=True)
                follow_submit = st.form_submit_button("추적 간격 검토", use_container_width=True)
            if follow_submit:
                st.session_state["coverage_review"] = followup_exam_review(
                    previous_exam, planned_exam, previous_status, special_case, first_year
                )
        review = st.session_state.get("coverage_review")
        if review:
            status_box(review.status, review.title, review.reasons)
            with st.expander("청구 전 확인자료"):
                for document in review.documents:
                    st.write(f"- {document}")

    with search_tab:
        query = st.text_input("검색어", placeholder="예: 추적검사, 스테로이드, 약제, 요추 배제")
        categories = st.multiselect(
            "범주",
            sorted({entry["category"] for entry in CRITERIA_LIBRARY}),
            placeholder="전체 범주",
        )
        results = search_criteria(query, categories)
        st.caption(f"{len(results)}개 기준 항목")
        for item in results:
            source = OFFICIAL_SOURCES[int(item["source_index"])]
            st.markdown(
                f"""
                <div class="policy-card">
                    <span class="tag">{item["category"]}</span>
                    <h4>{item["title"]}</h4>
                    <p>{item["body"]}</p>
                    <small>{item["reference"]} | {source["effective"]}</small>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.link_button("공식 원문 열기", source["url"], key=f"source_{item['title']}", use_container_width=False)

    with sources_tab:
        st.write("수록 기준은 아래 원문을 토대로 요약되었습니다. 운영 배포 전 개정 여부를 재확인하세요.")
        for source in OFFICIAL_SOURCES:
            st.markdown(f"**{source['title']}**  \n{source['issuer']} | {source['effective']}")
            st.link_button("심평원 원문", source["url"], key=f"official_{source['title']}")
        st.caption("의료기관 내부 검토 보조용이며 원문 고시·심사지침과 상충할 때에는 원문이 우선합니다.")
