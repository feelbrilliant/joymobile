"""조이모바일 지역별 안내·매장 예약 페이지 생성기

사용법:  python build.py <사이트 폴더>
  예)    python build.py C:\\Users\\user\\Documents\\git\\joymobile

만드는 것
  /지역/                      전국 허브
  /지역/<시도>/               시도 17개
  /지역/<시도>/<시군구>/       시군구 페이지
  /매장예약/                  전국 제휴 개통센터 + 예약 방법
  /assets/sub.css             하위 페이지 공통 스타일
  /sitemap.xml                홈 + 위 페이지 전부
  tools/centers_private.csv   (배포 안 됨) 화면 이름 ↔ 실제 센터 이름·주소·전화 대조표

원칙 (자료집 기준)
  - 방문 개통은 무조건 조이모바일 번호(010-4486-2532)·카톡으로 예약을 받아요. 센터 전화번호·상세 주소·실제 센터 이름은 페이지에 쓰지 않아요.
  - '앤텔레콤 공식/공식 대리점', SKT, eSIM, 과장 표현(무조건·100%·보장·최저가·공짜폰)은 쓰지 않아요.
"""
import csv, html, json, os, re, shutil, sys, urllib.parse
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from regions import SIDO, NEAR, DONG_FIX
DOMAIN = "https://xn--v52b2zt3w8a23h.com"
TODAY = "2026-12-24"
TEL, TEL_D = "01044862532", "010-4486-2532"
KAKAO = "http://pf.kakao.com/_qLfxiX/chat"
SELF = "https://www.n-telecom.co.kr/joymobile/view/open/selfopen_explain.aspx"
BUY = "https://www.n-telecom.co.kr/joymobile/view/buyusim/buyusim_step1.aspx"
E = html.escape

# ---------------------------------------------------------------- data
SD = {s: dict(short=s, legal=l, id=i, dists=d.split()) for s, l, i, d in SIDO}
ORDER = [s for s, *_ in SIDO]
ALIASES = {"서울", "서울시", "서울특별시", "부산", "부산광역시", "대구", "대구광역시", "인천", "인천광역시", "광주", "광주광역시",
           "대전", "대전시", "대전광역시", "울산", "울산광역시", "세종", "경기", "경기도", "강원", "강원도", "강원특별자치도",
           "충북", "충청북도", "충남", "충청남도", "전북", "전라북도", "전북특별자치도", "전남", "전라남도", "경북", "경상북도",
           "경남", "경상남도", "제주", "제주도", "제주특별자치도", "전남광주통합특별시"}


def url(*parts):
    """사이트 안 경로 (퍼센트 인코딩)"""
    p = "/" + "/".join(urllib.parse.quote(x) for x in parts) + "/"
    return p if parts else "/"


def load_centers():
    raw = json.load(open(os.path.join(HERE, "centers_raw.json"), encoding="utf-8"))
    out = []
    for c in raw["centers"]:
        s = c["region"]
        addr = " ".join([c.get("ADDR1", ""), c.get("ADDR2", "")]).strip()
        toks = [t for t in c["ADDR1"].split() if t not in ALIASES]
        dist = next((t for t in toks if t in SD[s]["dists"]), None)
        if not dist:
            raise SystemExit(f"시군구를 못 찾았어요: {c['CNT_NAME']} {c['ADDR1']}")
        name = c["CNT_NAME"]
        dong = DONG_FIX.get(name)
        if not dong:
            m = re.search(r"\(([^,)]+)", c["ADDR1"])
            if m and re.search(r"(동|가|읍|면)$", m.group(1).strip()):
                dong = m.group(1).strip()
        if not dong:
            m = re.search(r"\s(\S+?(?:동|읍|면))(?=\s|$)", c["ADDR1"])
            dong = m.group(1) if m and not re.search(r"(로|길)", m.group(1)) else None
        if not dong:  # 동 이름이 주소에 없으면 도로명으로 (예: 증신로)
            m = re.search(r"\s(\S+?(?:로|길))(?=\s|\d|$)", c["ADDR1"])
            if not m:
                raise SystemExit(f"동을 못 찾았어요: {name} {c['ADDR1']}  → regions.py DONG_FIX에 넣어 주세요")
            dong = m.group(1)
        dong = re.sub(r"\d+동$", "동", dong) if re.search(r"[가-힣]\d+동$", dong) else dong  # 용담1동 → 용담동
        out.append(dict(sido=s, dist=dist, dong=dong, real=name, addr=addr, tel=c.get("TEL", ""),
                        partner=c.get("CENTERYN") == "Y", code=c.get("CNT_CD")))
    # 화면 이름: '<동>점' (같은 동이 여러 곳이면 1호점, 2호점…)
    groups = defaultdict(list)
    for c in out:
        groups[(c["sido"], c["dist"], c["dong"])].append(c)
    for (s, d, dong), L in groups.items():
        L.sort(key=lambda x: x["code"] or "")
        for i, c in enumerate(L, 1):
            c["name"] = f"{dong}점" if len(L) == 1 else f"{dong} {i}호점"
    out.sort(key=lambda c: (ORDER.index(c["sido"]), SD[c["sido"]]["dists"].index(c["dist"]), c["name"]))
    return out, raw.get("fetched", TODAY)


CENTERS, FETCHED = load_centers()
BY_SIDO = defaultdict(list)
for c in CENTERS:
    BY_SIDO[c["sido"]].append(c)
TOTAL = len(CENTERS)


def short_dist(d):
    """강남구 → 강남 (두 글자 이름·시도 이름과 겹치면 그대로)"""
    if len(d) > 2 and d[-1] in "구시군":
        b = d[:-1]
        if b not in SD:
            return b
    return None


def disp(s, d=None):
    return f"{s} {d}" if d else s


def loc(c):
    return f"{c['sido']} {c['dist']} {c['dong']} 부근"


def sms_link(c=None, area=None):
    lines = ["[조이모바일 방문 개통 예약]"]
    if c:
        lines.append(f"희망 센터: {c['name']} ({loc(c)})")
    elif area:
        lines.append(f"사는 곳: {area}")
        lines.append("희망 센터: (가까운 곳으로 추천해 주세요)")
    else:
        lines.append("희망 센터: ")
    lines += ["희망 날짜·시간: ", "성함: ", "신규가입 / 번호이동: "]
    return "sms:" + TEL + "?&body=" + urllib.parse.quote("\n".join(lines))


def pick_centers(s, d=None, limit=6):
    """(이 시군구 안, 같은 시도, 가까운 다른 시도) 순서"""
    here = [c for c in BY_SIDO[s] if d and c["dist"] == d]
    same = [c for c in BY_SIDO[s] if c not in here]
    main = (here + same)[:limit]
    near = []
    if len(BY_SIDO[s]) < 4:
        for n in NEAR.get(s, []):
            near += BY_SIDO[n]
        near = near[:3] if main else near[:limit]
    return here, main, near


# ---------------------------------------------------------------- layout
def head(title, desc, path, ld):
    can = DOMAIN + path
    lds = "\n".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in ld)
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<meta name="robots" content="index,follow,max-image-preview:large">
<meta name="theme-color" content="#2F5FE6">
<link rel="canonical" href="{can}">
<meta property="og:type" content="website">
<meta property="og:locale" content="ko_KR">
<meta property="og:site_name" content="조이모바일">
<meta property="og:url" content="{can}">
<meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc)}">
<meta property="og:image" content="{DOMAIN}/assets/og-image.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/png" sizes="48x48" href="/assets/favicon-48.png">
<link rel="apple-touch-icon" sizes="180x180" href="/assets/apple-touch-icon.png">
<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<link rel="stylesheet" href="/assets/sub.css?v=1">
{lds}
</head>
<body>
"""


def header(cur):
    items = [("셀프개통", SELF, True), ("절약 계산기", "/#receipt", False), ("요금제", "/#plans", False),
             ("매장 예약", url("매장예약"), False), ("지역별 안내", url("지역"), False),
             ("유심 구매", BUY, True), ("자주 묻는 질문", "/#faq", False)]
    links = "".join(
        f'<a href="{h}"' + (' target="_blank" rel="noopener"' if ext else "") + (' class="on" aria-current="page"' if t == cur else "") + f">{t}</a>"
        for t, h, ext in items)
    return f"""<header>
  <div class="wrap nav">
    <a href="/" class="logo" aria-label="조이모바일 홈"><img src="/assets/joy-mascot.webp" width="38" height="38" alt="조이모바일 로고"><span>조이<b>모바일</b></span></a>
    <nav class="menu">{links}</nav>
    <div class="nav-cta">
      <a href="tel:{TEL}" class="btn btn-line btn-sm">📞 {TEL_D}</a>
      <a href="{SELF}" class="btn btn-joy btn-sm" target="_blank" rel="noopener">셀프개통 신청</a>
    </div>
  </div>
</header>
"""


def crumb(trail):
    parts = []
    for i, (t, h) in enumerate(trail):
        parts.append(f'<span aria-current="page">{E(t)}</span>' if i == len(trail) - 1 else f'<a href="{h}">{E(t)}</a><span aria-hidden="true">›</span>')
    return f'<nav class="crumb wrap" aria-label="현재 위치">{"".join(parts)}</nav>'


def crumb_ld(trail):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": t, "item": DOMAIN + h} for i, (t, h) in enumerate(trail)]}


def faq_ld(qas):
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": re.sub("<[^>]+>", "", a)}} for q, a in qas]}


def footer():
    return f"""<footer>
  <div class="wrap">
    <div class="logo"><img src="/assets/joy-mascot.webp" width="30" height="30" loading="lazy" alt=""><span>조이<b>모바일</b></span></div>
    <div class="fl"><a href="/">홈</a><a href="{url('지역')}">지역별 안내</a><a href="{url('매장예약')}">매장 예약</a><a href="/#plans">요금제</a><a href="/#faq">자주 묻는 질문</a></div>
    <address>
    <p>상호 조이모바일 · 대표 이기찬 · 사업자등록번호 814-17-02569</p>
    <p>주소 전남광주통합특별시 서구 상무화원로32번길 13-8, 2층</p>
    <p>상담 {TEL_D} · 카카오톡 채널 <a href="{KAKAO}" target="_blank" rel="noopener">'조이모바일선불폰'</a> · 인스타그램 <a href="https://www.instagram.com/joy_mobile_official/" target="_blank" rel="noopener">@joy_mobile_official</a></p>
    <p>상담 시간 평일 09:30–18:30 (점심 12:30–14:30) · 주말·공휴일 휴무 · 유심과 개통만 다루며 휴대폰 기기는 팔지 않아요</p>
    </address>
    <p style="margin-top:10px">© 2026 JOY MOBILE. All rights reserved.</p>
  </div>
</footer>
<div class="float">
  <a href="{SELF}" class="btn btn-joy" target="_blank" rel="noopener">셀프개통</a>
  <a href="{url('매장예약')}#reserve" class="btn btn-ink">방문 예약</a>
  <a href="{KAKAO}" target="_blank" rel="noopener" class="btn btn-kakao">카톡 상담</a>
  <a href="tel:{TEL}" class="btn call" aria-label="전화 상담">📞</a>
</div>
"""


def page(path, title, desc, ld, cur, body, script=""):
    return head(title, desc, path, ld) + header(cur) + body + footer() + (f"<script>{script}</script>\n" if script else "") + "</body>\n</html>\n"


# ---------------------------------------------------------------- blocks
def center_card(c, here=False):
    k = '<span class="k p">제휴 판매점</span>' if c["partner"] else '<span class="k">제휴 개통센터</span>'
    return (f'<div class="ct{" here" if here else ""}">{k}<b>{E(c["name"])}</b><span class="loc">📍 {E(loc(c))}</span>'
            f'<div class="go"><a class="btn btn-joy" href="{E(sms_link(c))}">문자로 예약</a><a class="btn btn-line" href="tel:{TEL}">전화 예약</a></div></div>')


def centers_block(s, d=None):
    here, main, near = pick_centers(s, d)
    name = disp(s, d)
    h = '<section class="sec" id="centers"><div class="wrap">'
    h += f'<p class="eyebrow">방문 개통 예약</p><h2>{E(name)} 근처 제휴 개통센터</h2>'
    if main:
        h += (f'<p class="sub">{E(s)}에는 제휴 개통센터가 <b>{len(BY_SIDO[s])}곳</b> 있어요. 방문은 <b>예약제</b>라서 조이모바일로 먼저 예약해 주세요. '
              f'예약이 확정되면 정확한 주소와 운영 시간을 알려드려요.</p>')
        h += '<div class="cts">' + "".join(center_card(c, c in here) for c in main) + "</div>"
    else:
        h += f'<p class="sub">{E(s)}에는 아직 제휴 개통센터가 없어요. 가까운 지역 센터를 조이모바일로 예약하거나, 집에서 셀프개통하세요.</p>'
    if near:
        h += f'<h3 class="near">가까운 다른 지역 센터</h3><div class="cts">' + "".join(center_card(c) for c in near) + "</div>"
    h += (f'<div class="ct-more"><a class="btn btn-line btn-sm" href="{url("매장예약")}#{SD[s]["id"]}">{E(s)} 센터 전체 보기</a>'
          f'<a class="btn btn-line btn-sm" href="{url("매장예약")}">전국 {TOTAL}곳 보기</a></div>')
    h += "</div></section>"
    return h


def ways_block(name, s):
    n = len(BY_SIDO[s])
    visit = f"{E(s)} 제휴 개통센터 {n}곳" if n else "가까운 지역 제휴 개통센터"
    return f"""<section class="sec"><div class="wrap">
<p class="eyebrow">개통 방법 2가지</p><h2>{E(name)}에서 선불폰 개통하는 방법</h2>
<p class="sub">집에서 바로 하거나, 가까운 센터에 예약하고 방문하세요.</p>
<div class="two">
  <div class="way main"><span class="tag">온라인 · 가장 빨라요</span><h3>셀프개통</h3>
    <p>{E(name)} 어디서든 집이나 회사에서 직접 신청해요. 신분증, 유심, 본인인증만 있으면 돼요.</p>
    <ul><li>신규가입 08:00~21:50 · 번호이동 10:00~19:50</li><li>쓰던 폰·번호 그대로</li><li>막히면 카톡으로 도와드려요</li></ul>
    <div class="btns"><a class="btn btn-joy" href="{SELF}" target="_blank" rel="noopener">셀프개통 신청하기</a><a class="btn btn-line" href="/#elig">개통 가능 확인</a></div></div>
  <div class="way"><span class="tag">오프라인 · 예약제</span><h3>방문 개통 예약</h3>
    <p>본인인증이 어렵거나 처음이라 걱정되면 {visit} 중 가까운 곳을 조이모바일로 예약하고 방문하세요.</p>
    <ul><li>예약은 조이모바일 전화·문자·카톡으로</li><li>예약 확정 후 주소 안내</li><li>신분증만 챙겨 오세요</li></ul>
    <div class="btns"><a class="btn btn-ink" href="#centers">가까운 센터 보기</a><a class="btn btn-kakao" href="{KAKAO}" target="_blank" rel="noopener">카톡 예약</a></div></div>
</div></div></section>"""


def steps_block(name):
    return f"""<section class="sec"><div class="wrap">
<p class="eyebrow">셀프개통 순서</p><h2>{E(name)} 선불폰 셀프개통 4단계</h2>
<div class="steps">
  <div class="step"><b>유심 준비</b><p>KT망은 바로유심, LG U+망은 모두의 원칩을 준비해요. 쓰던 유심은 다시 쓸 수 없어요.</p></div>
  <div class="step"><b>요금제 고르기</b><p>통화·데이터 쓰는 만큼 고르세요. 어렵다면 카톡으로 물어보세요.</p></div>
  <div class="step"><b>온라인 신청</b><p>본인인증 때 KT망은 '알뜰폰 - KT', LG U+망은 '알뜰폰 - LG'를 골라요.</p></div>
  <div class="step"><b>개통 완료</b><p>유심을 끼우고 재부팅하세요. 개통 당일까지 첫 충전을 해야 써요.</p></div>
</div></div></section>"""


def usim_block(name):
    return f"""<section class="sec"><div class="wrap">
<p class="eyebrow">유심 사는 곳</p><h2>{E(name)}에서 선불 유심 구하기</h2>
<div class="usim">
  <div><b>KT망 · 바로유심</b><p>이마트24, CU, GS25 같은 편의점에서 팔아요.</p></div>
  <div><b>LG U+망 · 모두의 원칩</b><p>이마트24, B마트, 지하철역 자판기, 온라인 쇼핑몰에서 살 수 있어요.</p></div>
</div>
<p class="note">편의점마다 재고가 달라요. 집으로 받고 싶다면 <a href="{BUY}" target="_blank" rel="noopener">조이모바일에서 유심 구매하기 →</a> · 교통카드를 쓰려면 NFC 유심을 고르세요.</p>
</div></section>"""


def plans_block(name):
    P = [("전화·문자만", "선불 LTE 기본1", "12,100", "데이터 300MB · 통화 50분 · 문자 30건"),
         ("가장 많이 써요", "선불 LTE 396", "39,600", "데이터 10.3GB(다 쓰면 3Mbps) · 통화·문자 무제한"),
         ("데이터 넉넉히", "선불 770", "77,000", "데이터 11GB + 매일 2GB · 통화·문자 무제한")]
    cards = "".join(f'<div class="pl"><span class="who">{w}</span><b>{n}</b><div class="pr">월 {p}<small>원</small></div><p>{s}</p></div>' for w, n, p, s in P)
    return f"""<section class="sec"><div class="wrap">
<p class="eyebrow">요금제</p><h2>{E(name)} 고객이 많이 고르는 선불 요금제</h2>
<p class="sub">KT망·LG U+망 모두 가능해요. 내 상황에 맞는 요금제는 홈에서 골라 드려요.</p>
<div class="plans">{cards}</div>
<p class="note">2026년 12월 요금표 기준이며 바뀔 수 있어요. <a href="/#plans">상황별 요금제 추천 받기 →</a> · <a href="/#receipt">지금 요금과 절약 금액 계산 →</a></p>
</div></section>"""


def faq_block(name, s, d=None):
    here, main, near = pick_centers(s, d)
    if here:
        visit = f"네. {E(name)} 안에 제휴 개통센터({E(here[0]['dong'])} 부근)가 있어요."
    elif main:
        visit = f"네. {E(s)}에 제휴 개통센터가 {len(BY_SIDO[s])}곳 있어요(예: {E(main[0]['dist'])} {E(main[0]['dong'])} 부근)."
    else:
        nn = near[0] if near else None
        visit = f"{E(s)}에는 아직 센터가 없지만, 가까운 {E(nn['sido'])} {E(nn['dist'])} 센터를 예약할 수 있어요." if nn else "가까운 지역 센터를 예약할 수 있어요."
    qas = [
        (f"{name}에서 선불 유심은 어디서 사나요?",
         "KT망 요금제용 바로유심은 이마트24·CU·GS25 같은 편의점에서, LG U+망 요금제용 모두의 원칩은 이마트24·B마트·지하철역 자판기·온라인 쇼핑몰에서 살 수 있어요. 편의점마다 재고가 다르니, 집으로 받고 싶다면 조이모바일에서 유심을 주문하세요."),
        (f"{name} 근처에서 방문 개통도 되나요?",
         visit + f" 방문은 예약제라서 조이모바일 전화·문자({TEL_D})나 카카오톡으로 먼저 예약해 주세요. 예약이 확정되면 정확한 주소와 운영 시간을 알려드려요. 방문할 때는 신분증을 챙겨 오세요."),
        ("다른 통신사에 미납이 있어도 선불폰 개통이 되나요?",
         "네. 선불은 다른 통신사에 미납이 있어도 개통할 수 있어요. 다만 조이모바일 쪽 회선에 미납이 있으면 개통이 안 돼요. 본인 명의로 본인인증이 되면 신용불량·연체가 있어도 셀프개통할 수 있어요."),
        ("셀프개통은 몇 시까지 할 수 있나요?",
         "신규가입은 매일 08:00~21:50, 번호이동은 10:00~19:50에 할 수 있어요. 번호이동은 일요일과 신정·설·추석 당일에는 셀프개통이 안 돼요."),
        ("쓰던 휴대폰과 번호를 그대로 쓸 수 있나요?",
         "네. 지금 쓰는 폰에 조이모바일 유심만 끼우면 돼요. 번호이동을 하면 쓰던 번호도 그대로 써요. 일부 오래된 기종은 안 될 수 있어요."),
        ("외국인이나 미성년자도 개통할 수 있나요?",
         "여권으로는 셀프개통이 안 되고, 미성년자는 보호자 서류가 필요해서 셀프개통이 안 돼요. 카톡·전화로 문의하시면 방법을 안내해 드려요."),
    ]
    items = "".join(f"<details><summary>{E(q)}</summary><p>{a}</p></details>" for q, a in qas)
    return (f'<section class="sec" id="faq"><div class="wrap"><p class="eyebrow">자주 묻는 질문</p><h2>{E(name)} 선불폰 자주 묻는 질문</h2>'
            f'<div class="faq">{items}</div></div></section>'), qas


def cta_block(name):
    return f"""<section class="sec"><div class="wrap"><div class="cta">
<div><h2>{E(name)}에서도 오늘 바로 개통해요</h2><p>막히는 부분은 카톡으로 물어보세요. 방문이 편하면 예약해 드려요.</p></div>
<div class="btns"><a class="btn" style="background:#fff;color:var(--joy)" href="{SELF}" target="_blank" rel="noopener">셀프개통 신청</a><a class="btn btn-kakao" href="{KAKAO}" target="_blank" rel="noopener">카톡 상담·예약</a></div>
</div></div></section>"""


def phead(trail, h1, kw, lead, badges):
    b = "".join(f"<span>{x}</span>" for x in badges)
    return (f'<div class="phead">{crumb(trail)}<div class="wrap phead-in"><div><h1>{h1}</h1>'
            + (f'<p class="kw">{E(kw)}</p>' if kw else "")
            + f'<p class="lead">{lead}</p><div class="badges">{b}</div></div>'
            f'<img src="/assets/joy-mascot.webp" width="180" height="180" alt="조이모바일 마스코트 조이몬"></div></div>')


# ---------------------------------------------------------------- pages
def kw_line(s, d=None):
    names = []
    if d:
        sd = short_dist(d)
        names = [f"{d}선불폰", f"{s}{d}선불폰"] + ([f"{sd}선불폰"] if sd else []) + [f"{d}알뜰폰", f"{s}{d}선불유심"]
    else:
        names = [f"{s}선불폰", f"{s}알뜰폰", f"{s}선불유심", f"{s}선불폰개통"]
    seen = []
    for n in names:
        if n not in seen:
            seen.append(n)
    return " · ".join(seen)


def legal_name(s, d=None):
    L = SD[s]["legal"]
    return f"{L} {d}" if d else L


def district_page(s, d):
    name = disp(s, d)
    path = url("지역", s, d)
    trail = [("홈", "/"), ("지역별 안내", url("지역")), (s, url("지역", s)), (d, path)]
    sd = short_dist(d)
    title = f"{s}{d}선불폰 · {(sd or d)}선불폰 개통 | {legal_name(s, d)} 선불폰·선불유심 셀프개통, 방문 개통 예약 - 조이모바일"
    desc = (f"{name} 선불폰 개통 안내. 다른 통신사 미납이 있어도 본인인증이 되면 집에서 셀프개통하고, 방문이 편하면 가까운 제휴 개통센터를 "
            f"조이모바일로 예약하세요. 유심 사는 곳·개통 시간·요금제까지 정리했어요.")
    here, main, near = pick_centers(s, d)
    if here:
        v = f"<b>{E(d)} 안({E(here[0]['dong'])} 부근)에 제휴 개통센터</b>가 있어서 방문 개통도 편해요."
    elif main:
        v = f"방문이 편하면 <b>{E(s)} 제휴 개통센터 {len(BY_SIDO[s])}곳</b> 중 가까운 곳을 예약하세요."
    else:
        v = "방문이 편하면 가까운 지역 제휴 개통센터를 예약하세요."
    alt = f" ({E(legal_name(s, d))})" if SD[s]["legal"].startswith("전남광주") else ""
    lead = f"{E(name)}{alt}에 계시면 집이나 회사에서 바로 선불폰을 셀프개통할 수 있어요. 신분증과 휴대폰, 유심만 준비하세요. {v}"
    badges = ["🏠 집에서 셀프개통", "📍 방문 개통 예약", "📱 쓰던 폰·번호 그대로", "💬 카톡 도움"]
    sib = "".join(f'<a href="{url("지역", s, x)}"' + (' class="cur" aria-current="page"' if x == d else "") + f">{E(x)}</a>" for x in SD[s]["dists"])
    faq_html, qas = faq_block(name, s, d)
    body = ("<main>" + phead(trail, f"<em>{E(name)}</em> 선불폰 개통 안내", kw_line(s, d), lead, badges)
            + ways_block(name, s) + centers_block(s, d) + steps_block(name) + usim_block(name) + plans_block(name) + faq_html
            + f'<section class="sec"><div class="wrap"><p class="eyebrow">다른 지역</p><h2>{E(s)} 다른 지역 선불폰</h2><div class="chips">{sib}</div>'
            + f'<p class="note"><a href="{url("지역", s)}">{E(s)} 전체 안내 →</a> · <a href="{url("지역")}">전국 지역별 안내 →</a></p></div></section>'
            + cta_block(name) + "</main>")
    ld = [crumb_ld(trail), faq_ld(qas), {"@context": "https://schema.org", "@type": "Service", "name": f"{name} 선불폰 개통",
          "serviceType": "선불폰 개통", "areaServed": {"@type": "AdministrativeArea", "name": legal_name(s, d)},
          "provider": {"@type": "Organization", "@id": DOMAIN + "/#org", "name": "조이모바일", "url": DOMAIN + "/", "telephone": TEL_D}}]
    return path, page(path, title, desc, ld, "지역별 안내", body)


def sido_page(s):
    path = url("지역", s)
    trail = [("홈", "/"), ("지역별 안내", url("지역")), (s, path)]
    L = SD[s]["legal"]
    title = f"{s}선불폰 개통 | {L} 선불폰·선불유심 셀프개통, 방문 개통 예약 - 조이모바일"
    desc = (f"{s} 지역 선불폰 개통 안내. 시·군·구별로 셀프개통 방법, 유심 사는 곳, 가까운 제휴 개통센터 방문 예약을 정리했어요. "
            f"다른 통신사 미납이 있어도 본인인증이 되면 개통할 수 있어요.")
    n = len(BY_SIDO[s])
    alt = f" ({E(L)})" if L != s and L.startswith("전남광주") else ""
    lead = (f"{E(s)}{alt} 어디서든 온라인으로 똑같이 개통할 수 있어요. "
            + (f"방문이 편하면 <b>{E(s)} 제휴 개통센터 {n}곳</b> 중 가까운 곳을 조이모바일로 예약하세요." if n else "방문이 편하면 가까운 지역 제휴 개통센터를 예약하세요."))
    chips = ""
    if SD[s]["dists"]:
        chips = ('<section class="sec"><div class="wrap"><p class="eyebrow">시·군·구 선택</p>'
                 f'<h2>{E(s)} 어느 지역이세요?</h2><p class="sub">사는 곳을 누르면 그 지역 안내를 볼 수 있어요.</p><div class="chips">'
                 + "".join(f'<a href="{url("지역", s, d)}">{E(d)}</a>' for d in SD[s]["dists"]) + "</div></div></section>")
    faq_html, qas = faq_block(s, s)
    body = ("<main>" + phead(trail, f"<em>{E(s)}</em> 선불폰 개통 안내", kw_line(s), lead, ["🏠 집에서 셀프개통", "📍 방문 개통 예약", "📱 쓰던 폰·번호 그대로"])
            + chips + ways_block(s, s) + centers_block(s) + steps_block(s) + usim_block(s) + faq_html
            + '<section class="sec"><div class="wrap"><p class="eyebrow">다른 시·도</p><h2>다른 지역 선불폰</h2><div class="chips">'
            + "".join(f'<a href="{url("지역", x)}"' + (' class="cur" aria-current="page"' if x == s else "") + f">{E(x)}</a>" for x in ORDER)
            + "</div></div></section>" + cta_block(s) + "</main>")
    ld = [crumb_ld(trail), faq_ld(qas), {"@context": "https://schema.org", "@type": "Service", "name": f"{s} 선불폰 개통",
          "serviceType": "선불폰 개통", "areaServed": {"@type": "AdministrativeArea", "name": L if L != "전남광주통합특별시" else f"{L} ({s})"},
          "provider": {"@type": "Organization", "@id": DOMAIN + "/#org", "name": "조이모바일", "url": DOMAIN + "/", "telephone": TEL_D}}]
    return path, page(path, title, desc, ld, "지역별 안내", body)


def hub_page():
    path = url("지역")
    trail = [("홈", "/"), ("지역별 안내", path)]
    title = "전국 지역별 선불폰 개통 안내 | 시·군·구별 셀프개통·방문 개통 예약 - 조이모바일"
    desc = "서울, 부산, 경기, 광주 등 전국 시·군·구별 선불폰 개통 안내. 집에서 셀프개통하거나, 가까운 제휴 개통센터를 조이모바일로 예약하고 방문하세요."
    jump = "".join(f'<a href="#{SD[s]["id"]}">{E(s)}</a>' for s in ORDER)
    blocks = ""
    for s in ORDER:
        n = len(BY_SIDO[s])
        chips = "".join(f'<a href="{url("지역", s, d)}" data-n="{E(s)} {E(d)} {E(SD[s]["legal"]) if not SD[s]["legal"].startswith("전남광주") else ""}">{E(d)}</a>' for d in SD[s]["dists"])
        if not chips:
            chips = f'<a href="{url("지역", s)}" data-n="{E(s)} {E(SD[s]["legal"])}" >{E(s)} 전체</a>'
        blocks += (f'<div class="sido" id="{SD[s]["id"]}"><h2><a href="{url("지역", s)}">{E(SD[s]["legal"]) if not SD[s]["legal"].startswith("전남광주") else E(s) + " · " + E(SD[s]["legal"])}</a>'
                   f'<small>{"제휴 개통센터 " + str(n) + "곳" if n else "센터 없음 · 가까운 지역 예약"}</small></h2><div class="chips">{chips}</div></div>')
    lead = f"사는 동네를 찾아보세요. 어느 지역이든 온라인으로 똑같이 개통할 수 있고, 방문이 편하면 전국 <b>{TOTAL}곳</b> 제휴 개통센터 중 가까운 곳을 예약할 수 있어요."
    body = ("<main>" + phead(trail, "전국 <em>지역별</em> 선불폰 개통 안내", "", lead, [f"📍 전국 제휴 개통센터 {TOTAL}곳", "🏠 어디서든 셀프개통"])
            + '<section class="sec"><div class="wrap"><label class="search"><span aria-hidden="true">🔍</span><input id="q" type="search" placeholder="지역 이름 검색 (예: 서구, 수원, 해운대)" aria-label="지역 이름 검색"></label>'
            + f'<div class="jump">{jump}</div><div id="list" style="margin-top:22px">{blocks}</div><p class="empty" id="empty">찾는 지역이 없어요. 시·군·구 이름으로 다시 검색해 보세요.</p></div></section>'
            + cta_block("우리 동네") + "</main>")
    script = """(()=>{const q=document.getElementById('q'),blocks=[...document.querySelectorAll('.sido')],em=document.getElementById('empty');
q.addEventListener('input',()=>{const v=q.value.trim().replace(/\\s+/g,'');let any=0;
blocks.forEach(b=>{let c=0;b.querySelectorAll('.chips a').forEach(a=>{const ok=!v||a.dataset.n.replace(/\\s+/g,'').includes(v);a.hidden=!ok;if(ok)c++;});
const hit=!v||c>0||b.querySelector('h2').textContent.includes(v);b.hidden=!hit;if(hit&&v&&!c)b.querySelectorAll('.chips a').forEach(a=>a.hidden=false);if(hit)any++;});
em.style.display=any?'none':'block';});})();"""
    ld = [crumb_ld(trail)]
    return path, page(path, title, desc, ld, "지역별 안내", body, script)


def store_page():
    path = url("매장예약")
    trail = [("홈", "/"), ("매장 예약", path)]
    title = f"선불폰 방문 개통 예약 | 전국 {TOTAL}곳 제휴 개통센터 - 조이모바일"
    desc = (f"본인인증이 어렵거나 처음이라 걱정되면 전국 {TOTAL}곳 제휴 개통센터에서 방문 개통하세요. "
            f"조이모바일 전화·문자({TEL_D})·카카오톡으로 예약하면 주소와 운영 시간을 알려드려요.")
    tabs = '<button type="button" data-r="all" aria-pressed="true">전체</button>' + "".join(
        f'<button type="button" data-r="{SD[s]["id"]}" aria-pressed="false">{E(s)} {len(BY_SIDO[s])}</button>' for s in ORDER if BY_SIDO[s])
    groups = ""
    for s in ORDER:
        if not BY_SIDO[s]:
            continue
        groups += (f'<div class="rgroup" id="{SD[s]["id"]}" data-r="{SD[s]["id"]}"><h3>{E(s)}<small>{len(BY_SIDO[s])}곳</small></h3>'
                   f'<div class="cts">' + "".join(center_card(c) for c in BY_SIDO[s]) + "</div></div>")
    reserve = f"""<section class="sec" id="reserve"><div class="wrap"><div class="reserve">
<div><p class="eyebrow" style="color:var(--sun)">방문 개통 예약</p><h2>예약은 조이모바일로 해 주세요</h2>
<p class="sub">센터마다 운영 시간이 달라서 예약제로 운영해요. 아래 번호로 전화·문자 주시거나 카톡으로 남겨 주세요.</p>
<div class="tel">{TEL_D}</div>
<div class="btns"><a class="btn btn-joy" href="{E(sms_link())}">문자로 예약</a><a class="btn btn-line" href="tel:{TEL}">전화로 예약</a><a class="btn btn-kakao" href="{KAKAO}" target="_blank" rel="noopener">카톡으로 예약</a></div>
<p class="rhours">예약 접수·안내: 평일 09:30–18:30 (점심 12:30–14:30) · 주말·공휴일 문의는 다음 영업일에 답해 드려요.</p></div>
<ol class="rsteps">
<li><b>센터 고르기</b>아래 목록에서 가까운 센터를 골라요. 잘 모르겠으면 사는 동네만 알려주세요.</li>
<li><b>조이모바일로 예약</b>희망 센터, 날짜·시간, 성함, 신규가입/번호이동을 보내 주세요.</li>
<li><b>주소 안내</b>예약이 확정되면 정확한 주소와 운영 시간을 문자로 알려드려요.</li>
<li><b>신분증 들고 방문</b>유심 준비부터 개통까지 센터에서 도와드려요.</li>
</ol></div></div></section>"""
    qas = [("방문 개통은 꼭 예약해야 하나요?", f"네. 센터마다 운영 시간이 달라서 조이모바일 전화·문자({TEL_D})나 카카오톡으로 먼저 예약해 주세요. 예약이 확정되면 정확한 주소와 운영 시간을 알려드려요."),
           ("방문할 때 무엇을 챙겨야 하나요?", "본인 신분증을 꼭 가져오세요. 쓰던 번호를 그대로 쓰려면(번호이동) 지금 쓰는 휴대폰도 함께 가져오세요."),
           ("우리 동네에 센터가 없으면 어떻게 하나요?", "집에서 온라인으로 셀프개통할 수 있어요. 본인인증만 되면 신규가입은 08:00~21:50, 번호이동은 10:00~19:50에 할 수 있어요. 막히면 카톡으로 도와드려요."),
           ("센터에 바로 찾아가도 되나요?", "예약 없이 가시면 운영 시간이 맞지 않거나 바로 도와드리기 어려울 수 있어요. 꼭 조이모바일로 먼저 예약해 주세요.")]
    faq = "".join(f"<details><summary>{E(q)}</summary><p>{E(a)}</p></details>" for q, a in qas)
    lead = (f"본인인증이 어렵거나 처음이라 걱정되면 가까운 센터에서 도와드려요. 전국 <b>{TOTAL}곳</b> 제휴 개통센터 중 한 곳을 골라 "
            f"<b>조이모바일로 예약</b>하고 신분증만 챙겨 방문하세요.")
    body = ("<main>" + phead(trail, f"선불폰 <em>방문 개통</em> 예약", "", lead, [f"📍 전국 {TOTAL}곳", "🪪 신분증만 챙기세요", "📞 예약은 조이모바일로"])
            + reserve
            + f'<section class="sec" id="list"><div class="wrap"><p class="eyebrow">제휴 개통센터</p><h2>전국 제휴 개통센터 {TOTAL}곳</h2>'
            + '<p class="sub">위치는 동 단위까지만 보여드려요. 정확한 주소는 예약 확정 후 알려드려요.</p>'
            + f'<div class="rtabs" role="group" aria-label="지역 고르기">{tabs}</div>{groups}'
            + f'<p class="note">센터 목록 {FETCHED} 기준 · 센터 사정에 따라 바뀔 수 있어요. 세종은 가까운 대전·충남·충북 센터를 예약해 주세요. · <a href="{url("지역")}">지역별 안내 보기 →</a></p></div></section>'
            + f'<section class="sec"><div class="wrap"><p class="eyebrow">자주 묻는 질문</p><h2>방문 개통 예약 자주 묻는 질문</h2><div class="faq">{faq}</div></div></section>'
            + cta_block("집에서도") + "</main>")
    script = """(()=>{const bs=[...document.querySelectorAll('.rtabs button')],gs=[...document.querySelectorAll('.rgroup')];
function show(r){bs.forEach(b=>b.setAttribute('aria-pressed',b.dataset.r===r));gs.forEach(g=>g.hidden=!(r==='all'||g.dataset.r===r));}
bs.forEach(b=>b.addEventListener('click',()=>show(b.dataset.r)));
const h=location.hash.slice(1);if(h&&gs.some(g=>g.dataset.r===h)){show(h);}})();"""
    ld = [crumb_ld(trail), faq_ld(qas)]
    return path, page(path, title, desc, ld, "매장 예약", body, script)


# ---------------------------------------------------------------- build
def write(root, path, content):
    rel = urllib.parse.unquote(path).strip("/")
    d = os.path.join(root, *rel.split("/")) if rel else root
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "index.html"), "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def main():
    if len(sys.argv) < 2:
        raise SystemExit("사용법: python build.py <사이트 폴더>")
    root = sys.argv[1]
    for sub in ("지역", "매장예약"):
        p = os.path.join(root, sub)
        if os.path.isdir(p):
            shutil.rmtree(p)
    pages = [hub_page(), store_page()]
    for s in ORDER:
        pages.append(sido_page(s))
        for d in SD[s]["dists"]:
            pages.append(district_page(s, d))
    for path, html_ in pages:
        write(root, path, html_)
    os.makedirs(os.path.join(root, "assets"), exist_ok=True)
    shutil.copy(os.path.join(HERE, "sub.css"), os.path.join(root, "assets", "sub.css"))
    urls = [("/", "1.0", "weekly")] + [(p, "0.8" if p in (url("지역"), url("매장예약")) else "0.6", "monthly") for p, _ in pages]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for p, pr, cf in urls:
        sm.append(f"  <url>\n    <loc>{DOMAIN}{p}</loc>\n    <lastmod>{TODAY}</lastmod>\n    <changefreq>{cf}</changefreq>\n    <priority>{pr}</priority>\n  </url>")
    sm.append("</urlset>")
    open(os.path.join(root, "sitemap.xml"), "w", encoding="utf-8", newline="\n").write("\n".join(sm) + "\n")
    with open(os.path.join(HERE, "centers_private.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["화면 이름", "시도", "시군구", "동", "구분", "실제 센터 이름", "주소", "센터 전화"])
        for c in CENTERS:
            w.writerow([c["name"], c["sido"], c["dist"], c["dong"], "제휴 판매점" if c["partner"] else "개통센터", c["real"], c["addr"], c["tel"]])
    print(f"페이지 {len(pages)}개, 사이트맵 URL {len(urls)}개, 센터 {TOTAL}곳")


if __name__ == "__main__":
    main()
