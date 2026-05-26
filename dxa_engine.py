"""Rule-based DXA interpretation and Korean coverage-reference helpers.

The module intentionally contains no UI code so its calculations can be tested
and revised independently when HIRA/MOHW criteria change.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from statistics import mean
from typing import Iterable


EVALUATION_EFFECTIVE_DATE = "2025-06-01"
EXAM_STANDARD_EFFECTIVE_DATE = "2024-01-01"
MEDICATION_STANDARD_EFFECTIVE_DATE = "2024-05-01"

SPINE_LABELS = ("L1", "L2", "L3", "L4")
HIP_LABELS = {
    "right_total": "우측 Total hip",
    "right_neck": "우측 Femur neck",
    "left_total": "좌측 Total hip",
    "left_neck": "좌측 Femur neck",
}

EXCLUSION_REASONS = (
    "평가 포함",
    "골절",
    "퇴행성 변화",
    "주변 요추와 T-score 차이 1.0 이상",
    "보형물 등 구조적 변화",
    "기타 명확한 사유(기록 확인)",
)

OFFICIAL_SOURCES = (
    {
        "title": "DXA 중심골 결과 평가방법",
        "issuer": "건강보험심사평가원 공고 제2025-132호(약제)",
        "effective": "2025-06-01 진료분부터",
        "url": "https://www.hira.or.kr/rc/insu/insuadtcrtr/InsuAdtCrtrPopup.do?mtgHmeDd=20250601&mtgMtrRegSno=0003&sno=2",
    },
    {
        "title": "다334 골밀도검사의 급여기준",
        "issuer": "보건복지부 고시 제2023-293호(행위)",
        "effective": "2024-01-01 시행",
        "url": "https://www.hira.or.kr/rc/insu/insuadtcrtr/InsuAdtCrtrPopup.do?mtgHmeDd=20231229&mtgMtrRegSno=0031&sno=6",
    },
    {
        "title": "골다공증치료제 일반원칙",
        "issuer": "보건복지부 고시 제2024-72호(약제)",
        "effective": "2024-05-01 시행",
        "url": "https://www.hira.or.kr/rc/insu/insuadtcrtr/InsuAdtCrtrPopup.do?mtgHmeDd=20240501&mtgMtrRegSno=0001&sno=1",
    },
)

CRITERIA_LIBRARY = (
    {
        "category": "평가방법",
        "title": "중심골 DXA 결과값 선택",
        "reference": "공고 제2025-132호",
        "body": (
            "요추는 L1-L4 4부위 T-score 평균값으로 평가하는 것이 원칙이며, "
            "평가 가능한 요추가 최소 2부위 이상이어야 합니다. 대퇴는 total hip "
            "또는 femur neck 중 낮은 부위를 사용하며, 요추와 대퇴를 모두 측정한 "
            "경우에도 더 낮은 결과를 기준으로 평가합니다."
        ),
        "keywords": "중심골 DXA 요추 L1 L2 L3 L4 대퇴 total neck 평균 최저치",
        "source_index": 0,
    },
    {
        "category": "평가방법",
        "title": "요추 배제 사유",
        "reference": "공고 제2025-132호",
        "body": (
            "명확한 사유가 없는 요추는 임의 배제할 수 없습니다. 공고에 제시된 "
            "배제 사유에는 골절, 퇴행성 변화, 주변 요추와 T-score 차이 1.0 이상, "
            "보형물 등 구조적 변화 등이 포함됩니다. 3부위 이상 배제 시 요추 "
            "측정결과는 평가에 사용할 수 없습니다."
        ),
        "keywords": "배제 골절 퇴행성 변화 차이 보형물 구조적 변화",
        "source_index": 0,
    },
    {
        "category": "검사급여",
        "title": "18세 이상 최초 검사 급여대상",
        "reference": "고시 제2023-293호",
        "body": (
            "65세 이상 여성, 70세 이상 남성, 고위험요소가 1개 이상 있는 "
            "65세 미만 폐경 후 여성, 비정상적으로 1년 이상 무월경인 폐경 전 "
            "여성, 비외상성 골절, 골다공증 유발 질환, 골다공증 유발 약물 복용 "
            "중 또는 3개월 이상 투여 계획, 기타 반드시 필요한 경우가 대상입니다."
        ),
        "keywords": "최초 초진 진단 여성 남성 폐경 무월경 골절 질환 약물",
        "source_index": 1,
    },
    {
        "category": "검사급여",
        "title": "18세 이상 추적검사 간격",
        "reference": "고시 제2023-293호",
        "body": (
            "일반 추적검사는 1년 이상 간격이며, 정상골밀도로 확인된 경우는 "
            "2년입니다. 치료효과 판정 목적의 추적검사는 중심골에서 실시한 "
            "경우에 한해 인정됩니다. 불가피하게 간격을 충족하지 못하면 "
            "4주 범위 내 조기 시행을 인정할 수 있습니다."
        ),
        "keywords": "추적검사 재검사 간격 1년 2년 정상 중심골 4주",
        "source_index": 1,
    },
    {
        "category": "검사급여",
        "title": "추적검사 예외",
        "reference": "고시 제2023-293호",
        "body": (
            "스테로이드를 3개월 이상 복용하거나 부갑상선기능항진증으로 "
            "약물치료를 받는 경우, 중심골 검사에서 종전 결과가 정상이라면 "
            "첫 1년에 1회, 이후 2년에 1회이며, T-score가 -3 이하이면 첫 "
            "1년은 6개월에 1회씩, 이후 1년에 1회 가능합니다. 임신·수유 "
            "연관 골다공증성 골절 의심은 6개월 간격으로 2회입니다."
        ),
        "keywords": "스테로이드 부갑상선 임신 수유 6개월 예외",
        "source_index": 1,
    },
    {
        "category": "검사급여",
        "title": "10세 이상 18세 미만 DXA",
        "reference": "고시 제2023-293호",
        "body": (
            "국내 소아청소년 참고치가 있는 DXA를 사용하고 적응증에 해당하면 "
            "선별급여(본인부담률 80%) 대상입니다. 추적은 Z-score > -1.0이면 "
            "2년에 1회, -2.0 이상 -1.0 이하면 1년에 1회, -2.0 미만이면 "
            "첫 1년 6개월 간격 후 이후 1년에 1회입니다."
        ),
        "keywords": "소아 청소년 선별급여 80 Z-score",
        "source_index": 1,
    },
    {
        "category": "약제",
        "title": "골다공증치료제 시작 기준의 핵심",
        "reference": "고시 제2024-72호",
        "body": (
            "칼슘 및 Estrogen 제제 등은 골밀도검사 T-score가 -1.0 이하인 "
            "경우가 기준입니다. Elcatonin, Raloxifene, Bazedoxifene, "
            "활성형 Vit D3, Bisphosphonate 제제 등은 중심골 DXA T-score "
            "-2.5 이하, QCT 80 mg/cm3 이하, 그 밖의 골밀도 측정은 T-score "
            "-3.0 이하 또는 인정 부위의 골다공증성 골절 확인 등이 투여대상 "
            "기준에 포함됩니다. 실제 적용은 약제별 허가사항과 투여기간을 함께 확인합니다."
        ),
        "keywords": "약제 치료제 칼슘 estrogen bisphosphonate raloxifene QCT 골절",
        "source_index": 2,
    },
)


@dataclass(frozen=True)
class DxaResult:
    spine_average: float | None
    spine_used: tuple[str, ...]
    spine_excluded: tuple[str, ...]
    hip_lowest: float | None
    hip_site: str | None
    reference_score: float | None
    reference_site: str | None
    classification: str
    rationale: str
    review_flags: tuple[str, ...]


@dataclass(frozen=True)
class CoverageReview:
    status: str
    title: str
    reasons: tuple[str, ...]
    documents: tuple[str, ...]


def _format_score(score: float) -> str:
    return f"{score:.2f}"


def diagnostic_label(score: float | None, use_z_score: bool = False) -> str:
    if score is None:
        return "판정 불가"
    if use_z_score:
        return "연령 기대치 이하" if score <= -2.0 else "연령 기대 범위 내"
    if score <= -2.5:
        return "골다공증 범위"
    if score < -1.0:
        return "골감소증 범위"
    return "정상 범위"


def analyze_dxa(
    spine_scores: dict[str, float | None],
    exclusion_reasons: dict[str, str],
    hip_scores: dict[str, float | None],
    use_z_score: bool = False,
) -> DxaResult:
    """Evaluate eligible central-bone measurements under HIRA DXA rules."""
    flags: list[str] = []
    included_spine = [
        label
        for label in SPINE_LABELS
        if spine_scores.get(label) is not None
        and exclusion_reasons.get(label, "평가 포함") == "평가 포함"
    ]
    excluded_spine = [
        label
        for label in SPINE_LABELS
        if spine_scores.get(label) is not None
        and exclusion_reasons.get(label, "평가 포함") != "평가 포함"
    ]

    if excluded_spine:
        flags.append(
            "요추 배제 시 검사결과지 또는 영상에서 명확한 배제 사유가 확인되어야 합니다."
        )

    for first, second in zip(SPINE_LABELS, SPINE_LABELS[1:]):
        if first in included_spine and second in included_spine:
            gap = abs(float(spine_scores[first]) - float(spine_scores[second]))
            if gap >= 1.0:
                flags.append(
                    f"{first}-{second} T-score 차이가 {gap:.2f}입니다. "
                    "배제 필요성과 사유 기록을 검토하세요."
                )

    spine_average: float | None = None
    if len(included_spine) >= 2:
        spine_average = mean(float(spine_scores[label]) for label in included_spine)
    elif any(spine_scores.get(label) is not None for label in SPINE_LABELS):
        flags.append("평가 가능한 요추가 2부위 미만이므로 요추 결과는 기준값으로 사용할 수 없습니다.")

    present_hips = {
        HIP_LABELS[key]: float(value)
        for key, value in hip_scores.items()
        if key in HIP_LABELS and value is not None
    }
    hip_site: str | None = None
    hip_lowest: float | None = None
    if present_hips:
        hip_site, hip_lowest = min(present_hips.items(), key=lambda item: item[1])

    candidates: list[tuple[str, float]] = []
    if spine_average is not None:
        candidates.append((f"요추 평균 ({', '.join(included_spine)})", spine_average))
    if hip_lowest is not None and hip_site is not None:
        candidates.append((hip_site, hip_lowest))

    if not candidates:
        return DxaResult(
            spine_average=spine_average,
            spine_used=tuple(included_spine),
            spine_excluded=tuple(excluded_spine),
            hip_lowest=hip_lowest,
            hip_site=hip_site,
            reference_score=None,
            reference_site=None,
            classification="판정 불가",
            rationale="평가 가능한 중심골 T-score 값을 입력하세요.",
            review_flags=tuple(flags),
        )

    reference_site, reference_score = min(candidates, key=lambda item: item[1])
    classification = diagnostic_label(reference_score, use_z_score=use_z_score)
    scale_name = "Z-score" if use_z_score else "T-score"
    rationale = (
        f"심사지침상 사용 가능한 중심골 중 가장 낮은 값인 {reference_site}의 "
        f"{scale_name} {_format_score(reference_score)}를 기준값으로 선택했습니다."
    )
    if use_z_score:
        flags.append(
            "Z-score 안내는 임상 해석 보조입니다. 약제 급여 T-score 기준 적용 여부는 환자군과 고시를 별도 확인하세요."
        )

    return DxaResult(
        spine_average=spine_average,
        spine_used=tuple(included_spine),
        spine_excluded=tuple(excluded_spine),
        hip_lowest=hip_lowest,
        hip_site=hip_site,
        reference_score=reference_score,
        reference_site=reference_site,
        classification=classification,
        rationale=rationale,
        review_flags=tuple(flags),
    )


def initial_exam_review(
    age: int,
    sex: str,
    indications: Iterable[str],
    postmenopausal: bool = False,
) -> CoverageReview:
    selected = set(indications)
    reasons: list[str] = []
    if age >= 18:
        if sex == "여성" and age >= 65:
            reasons.append("65세 이상 여성")
        if sex == "남성" and age >= 70:
            reasons.append("70세 이상 남성")
        if sex == "여성" and age < 65 and postmenopausal and "고위험요소" in selected:
            reasons.append("65세 미만 폐경 후 여성으로 고위험요소 선택")
        mapping = {
            "1년 이상 무월경": "비정상적으로 1년 이상 무월경인 폐경 전 여성",
            "비외상성 골절": "비외상성 골절",
            "골다공증 유발 질환": "골다공증 유발 질환",
            "골다공증 유발 약물": "골다공증 유발 약물 복용 또는 3개월 이상 계획",
            "기타 의학적 필요": "기타 검사가 반드시 필요한 사유",
        }
        reasons.extend(mapping[item] for item in mapping if item in selected)
        status = "기준 부합 가능" if reasons else "추가 확인 필요"
        title = "성인 진단 시 검사 급여대상 검토"
    elif age >= 10:
        qualifying = {"골다공증 유발 질환", "골다공증 유발 약물", "기타 의학적 필요"}
        reasons = [item for item in selected if item in qualifying]
        status = "선별급여 검토 가능" if reasons else "추가 확인 필요"
        title = "소아청소년 DXA 선별급여 검토"
    else:
        status = "기준 범위 외"
        title = "10세 미만"
        reasons = ["앱에 수록된 다334 기준의 대상 연령 범위 밖입니다."]

    return CoverageReview(
        status=status,
        title=title,
        reasons=tuple(reasons) if reasons else ("선택된 급여대상 요건이 없습니다.",),
        documents=("진료기록상 적응증", "검사결과지 및 검사일", "장비/검사 부위 확인"),
    )


def followup_exam_review(
    previous_exam: date,
    planned_exam: date,
    previous_status: str,
    special_case: str,
    first_year: bool,
) -> CoverageReview:
    days = (planned_exam - previous_exam).days
    if days < 0:
        return CoverageReview(
            status="입력 확인 필요",
            title="추적검사 시점",
            reasons=("예정 검사일이 종전 검사일보다 빠릅니다.",),
            documents=(),
        )

    target_days = 365
    basis = "일반 추적검사는 1년 이상 간격"
    if previous_status == "정상골밀도":
        target_days = 730
        basis = "정상골밀도 확인 시 추적검사는 2년 간격"
    if special_case == "스테로이드/부갑상선 치료" and previous_status == "T-score -3 이하" and first_year:
        target_days = 183
        basis = "특례: 첫 1년 동안 T-score -3 이하이면 6개월 간격"
    if special_case == "임신·수유 연관 골절 의심":
        target_days = 183
        basis = "특례: 임신·수유 연관 골다공증성 골절 의심 시 6개월 간격 2회"

    early_allowance = 28
    meets_interval = days >= target_days - early_allowance
    status = "기준 부합 가능" if meets_interval else "간격 미충족 가능성"
    detail = f"검사 간격 {days}일 / 기준 간격 약 {target_days}일. {basis}."
    if meets_interval and days < target_days:
        detail += " 불가피한 사유가 있는 경우의 4주 범위 조기 시행 규정을 적용하려면 사유 기록이 필요합니다."
    return CoverageReview(
        status=status,
        title="성인 추적검사 급여간격 검토",
        reasons=(detail,),
        documents=("종전 골밀도 결과", "치료효과 판정 시 중심골 검사 여부", "조기 시행 시 불가피한 사유"),
    )


def medication_review(reference_t_score: float | None, fragility_fracture: bool) -> tuple[str, ...]:
    if reference_t_score is None and not fragility_fracture:
        return ("중심골 T-score 또는 인정 가능한 골다공증성 골절 정보를 입력하면 약제 기준을 보조 검토합니다.",)
    messages: list[str] = []
    if reference_t_score is not None and reference_t_score <= -1.0:
        messages.append("T-score -1.0 이하: 칼슘 및 Estrogen 제제 등 기준에 해당할 가능성이 있습니다.")
    if reference_t_score is not None and reference_t_score <= -2.5:
        messages.append("중심골 DXA T-score -2.5 이하: 고시 열거 골다공증치료제 투여대상 기준에 해당할 가능성이 있습니다.")
    if fragility_fracture:
        messages.append("골다공증성 골절 인정 부위가 영상 등에서 확인되면 약제 투여대상 기준 검토가 가능합니다.")
    if not messages:
        messages.append("입력된 중심골 T-score만으로는 앱에 수록된 약제 시작 역치에 도달하지 않습니다.")
    messages.append("약제별 허가사항, 투여기간, 추적검사 및 최신 고시를 처방 전 반드시 확인하세요.")
    return tuple(messages)


def search_criteria(query: str, categories: Iterable[str]) -> tuple[dict[str, object], ...]:
    selected = set(categories)
    normalized = query.strip().lower()
    matches = []
    for item in CRITERIA_LIBRARY:
        if selected and item["category"] not in selected:
            continue
        haystack = " ".join(str(item[field]) for field in ("title", "body", "keywords")).lower()
        if normalized and normalized not in haystack:
            continue
        matches.append(item)
    return tuple(matches)
