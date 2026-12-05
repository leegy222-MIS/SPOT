"""
경쟁시설(스터디카페·독서실) 정리 + 행정동별 집계 + 건수 기록
담당: 박성민 (스크립트는 AI 도움을 받아 작성, 업종·고시원 제외 기준 확정과 결과 검토는 직접 진행)
자세한 기준과 단계별 건수: docs/competitor_cleaning.md
입력: 소상공인시장진흥공단 상가(상권)정보 '서울' CSV
사용: python3 competitor_count.py 서울파일.csv [생활인구_폴더]
      예) python3 competitor_count.py 상가정보_서울.csv population_28days
      (생활인구 폴더를 같이 주면 427개 동 기준으로 0곳 채우기 + 매칭 실패 동까지 확인)
"""
import sys
import pandas as pd

# ---- 기준 (검증표에 그대로 기록) ----
STUDY_KEYWORDS = "독서실|스터디"                        # 업종명 필터
GOSIWON_KEYWORDS = "고시원|고시텔|리빙텔|원룸텔"         # 고시원 제외 기준(상호명)

path = sys.argv[1]
try:
    df = pd.read_csv(path, dtype=str, encoding="utf-8-sig", low_memory=False)
except UnicodeDecodeError:
    df = pd.read_csv(path, dtype=str, encoding="cp949", low_memory=False)
df.columns = df.columns.str.strip()

def col(*names):
    for n in names:
        if n in df.columns:
            return n
    return None

C_NAME = col("상호명")
C_SMALL = col("상권업종소분류명")
C_KSIC = col("표준산업분류명")
C_SIDO = col("시도명")
C_DONG_CD = col("행정동코드")
C_DONG_NM = col("행정동명")
C_ID = col("상가업소번호")
C_ADDR = col("도로명주소", "지번주소")

missing = [n for n, c in [("상호명", C_NAME), ("상권업종소분류명", C_SMALL),
                          ("행정동코드", C_DONG_CD), ("행정동명", C_DONG_NM)] if c is None]
if missing:
    print("필수 열이 없음:", missing)
    print("파일의 열 목록:", list(df.columns))
    sys.exit(1)

log = []
def record(step, n, note=""):
    log.append({"단계": step, "건수": n, "비고": note})

record("0. 원본(파일 전체)", len(df), path)

# 1) 서울만
if C_SIDO:
    df = df[df[C_SIDO].str.contains("서울", na=False)]
record("1. 서울 업소", len(df))

# 2) 업종 필터: 소분류명(또는 표준산업분류명)에 독서실/스터디
mask = df[C_SMALL].str.contains(STUDY_KEYWORDS, na=False)
if C_KSIC:
    mask |= df[C_KSIC].str.contains("독서실", na=False)
study = df[mask].copy()
record("2. 업종 필터(독서실·스터디카페)", len(study), f"키워드: {STUDY_KEYWORDS}")

print("[확인] 걸린 업종명 ↓ (엉뚱한 업종이 섞였는지 확인)")
print(study[C_SMALL].value_counts().to_string())
if C_KSIC:
    print(study[C_KSIC].value_counts().to_string())

# 참고: 상호명엔 스터디/독서실이 있는데 업종이 다른 곳 (집계 제외, 확인용)
name_only = df[~mask & df[C_NAME].str.contains("스터디카페|독서실", na=False)]
record("(참고) 상호명만 일치·업종 다름", len(name_only), "집계 미포함, 확인용 목록")

# 3) 고시원 제외: 상호명에 고시원류 OR 표준산업분류가 고시원·숙박(숙박형)
gosi = (study[C_NAME].str.contains(GOSIWON_KEYWORDS, na=False)
        | study[C_SMALL].str.contains("고시원", na=False))
if C_KSIC:
    gosi |= study[C_KSIC].str.contains("고시원|숙박", na=False)
removed_gosi = study[gosi]
study = study[~gosi]
record("3. 고시원·숙박형 제외", -len(removed_gosi),
       f"상호명: {GOSIWON_KEYWORDS} / 표준산업분류: 고시원·숙박 포함")

# 3-1, 3-2) 이름 기준 제외 — '스터디·독서실'이 이름에 없는 곳만 대상
NAME = study[C_NAME].fillna("")
has_study = NAME.str.contains("스터디|독서실")
nonstudy = ~has_study & NAME.str.contains("파티룸|키즈룸|룸카페")
lodging = (~has_study & ~nonstudy
           & (NAME.str.contains("하우스|레지던스|원룸|스테이(?!지)") | NAME.str.endswith("텔")))
removed_gosi = pd.concat([
    removed_gosi.assign(제외사유="상호명(고시원류) 또는 표준산업분류(고시원·숙박)"),
    study[lodging].assign(제외사유="숙박형 이름(하우스·레지던스·원룸·스테이·~텔)"),
    study[nonstudy].assign(제외사유="비학습 공간(파티룸·키즈룸·룸카페)"),
])
record("3-1. 숙박형 이름 제외", -int(lodging.sum()),
       "이름에 스터디·독서실 없이 하우스·레지던스·원룸·스테이·~텔")
record("3-2. 비학습 공간 제외", -int(nonstudy.sum()),
       "이름에 스터디·독서실 없이 파티룸·키즈룸·룸카페")
study = study[~(lodging | nonstudy)]

# 판단 보류(유지): 위 규칙엔 안 걸렸지만 이름이 애매한 곳
NAME = study[C_NAME].fillna("")
review = study[~NAME.str.contains("스터디|독서실")
               & NAME.str.contains("하우스|레지던스|룸|텔|스테이|숙소")]
record("(참고) 판단 보류·유지", len(review), "업종 기준에 따라 유지, 목록만 기록")

# 4) 중복 제거
before = len(study)
if C_ID:
    study = study.drop_duplicates(subset=[C_ID])
if C_ADDR:
    study = study.drop_duplicates(subset=[C_NAME, C_ADDR])
record("4. 중복 제거", -(before - len(study)), "상가업소번호 / 상호명+주소 기준")

# 5) 행정동코드 결측
no_code = study[study[C_DONG_CD].isna()]
study = study[study[C_DONG_CD].notna()]
record("5. 행정동코드 없음 제외", -len(no_code))
record("6. 최종 경쟁시설", len(study))

# 결합용 코드 (상가정보 10자리, 생활인구가 8자리면 '행정동코드_8'로 결합)
study["행정동코드"] = study[C_DONG_CD].str.strip()
study["행정동코드_8"] = study["행정동코드"].str[:8]

by_dong = (study.groupby(["행정동코드", "행정동코드_8", C_DONG_NM])
           .size().reset_index(name="시설수")
           .sort_values("시설수", ascending=False))
record("7. 시설 1곳 이상 행정동 수", len(by_dong))

# 8) (선택) 생활인구 427개 동 기준으로 맞추기: 0곳 동 채우기 + 매칭 안 되는 동 찾기
if len(sys.argv) > 2:
    import glob, os
    p = sys.argv[2]
    pop_file = p if p.endswith(".csv") else sorted(glob.glob(os.path.join(p, "*_raw.csv")))[0]
    pop = pd.read_csv(pop_file, dtype=str, encoding="utf-8-sig", usecols=["H_DNG_CD"])
    pop_codes = pd.DataFrame({"행정동코드_8": sorted(pop["H_DNG_CD"].str.strip().unique())})
    # 동 이름은 서울 전체 업소에서 가져와 0곳 동도 이름이 보이게
    names = (df.dropna(subset=[C_DONG_CD])
               .assign(행정동코드_8=lambda x: x[C_DONG_CD].str.strip().str[:8])
               .drop_duplicates("행정동코드_8")[["행정동코드_8", C_DONG_NM]])
    all_dong = (pop_codes.merge(names, on="행정동코드_8", how="left")
                .merge(by_dong[["행정동코드_8", "시설수"]], on="행정동코드_8", how="left"))
    all_dong["시설수"] = all_dong["시설수"].fillna(0).astype(int)
    unmatched = by_dong[~by_dong["행정동코드_8"].isin(pop_codes["행정동코드_8"])]
    record("8. 생활인구 기준 행정동 수", len(pop_codes), os.path.basename(pop_file))
    record("9. 시설 0곳 행정동 수", int((all_dong["시설수"] == 0).sum()), "0으로 채움")
    record("10. 생활인구에 없는 동(매칭 실패)", len(unmatched),
           f"해당 시설 {int(unmatched['시설수'].sum())}곳 — 동 개편 여부 확인")
    all_dong.to_csv("04b_행정동별_시설수_전체동.csv", encoding="utf-8-sig", index=False)
    unmatched.to_csv("06_매칭실패_행정동.csv", encoding="utf-8-sig", index=False)

# 저장 (맥 엑셀에서 안 깨지게 utf-8-sig)
out = dict(encoding="utf-8-sig", index=False)
removed_gosi.to_csv("02_고시원_제외목록.csv", **out)
review.to_csv("검토_판단보류.csv", **out)
name_only.to_csv("확인필요_상호명만일치.csv", **out)
study.to_csv("03_최종_시설목록.csv", **out)
by_dong.to_csv("04_행정동별_시설수.csv", **out)
pd.DataFrame(log).to_csv("05_건수기록.csv", **out)

print("\n[건수 기록]")
print(pd.DataFrame(log).to_string(index=False))
print("\n저장: 02_고시원_제외목록 / 03_최종_시설목록 / 04_행정동별_시설수 / 05_건수기록 / 확인필요_상호명만일치 / 검토_판단보류"
      + (" / 04b_행정동별_시설수_전체동 / 06_매칭실패_행정동" if len(sys.argv) > 2 else ""))
