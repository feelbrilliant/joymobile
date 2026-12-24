"""앤텔레콤 센터안내(info.n-telecom.co.kr → 센터안내)에서 전국 개통센터 목록을 받아 centers_raw.json에 저장해요.

사용법:  python fetch_centers.py
센터가 새로 생기거나 없어지면 이걸 다시 돌린 다음 build.py를 돌리면 돼요.
"""
import http.cookiejar, json, os, time, urllib.request

BASE = "https://lgusobija.n-telecom.co.kr"
PAGE = BASE + "/view/merge/info/AgcdInfo_pc.aspx"
API = BASE + "/common/component/info/AjaxAgcdInfo.aspx"
# 센터안내 페이지의 지역 버튼 순서와 코드
AREAS = [("서울", "J01"), ("경기", "J06"), ("인천", "J03"), ("강원", "J07"), ("대전", "J04"), ("광주", "J15"),
         ("전남", "J11"), ("전북", "J10"), ("충남", "J09"), ("충북", "J08"), ("대구", "J05"), ("경북", "J12"),
         ("울산", "J16"), ("부산", "J02"), ("경남", "J13"), ("제주", "J14")]

def main():
    jar = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    op.addheaders = [("User-Agent", "Mozilla/5.0"), ("Referer", PAGE)]
    op.open(PAGE, timeout=30).read()
    out = []
    for name, code in AREAS:
        body = json.dumps({"header": [{"type": "01"}], "body": [{"area_cd": code, "agnm": "", "key": ""}]}).encode()
        req = urllib.request.Request(API, data=body, headers={"Content-Type": "application/json; charset=UTF-8",
                                                              "X-Requested-With": "XMLHttpRequest"})
        d = json.loads(op.open(req, timeout=30).read().decode("utf-8-sig"))
        if d.get("RESULT") != "Y":
            raise SystemExit(f"{name}: 조회 실패 {d.get('RESULTMSG')}")
        for c in d.get("DATA", []):
            c = {k: (v.strip() if isinstance(v, str) else v) for k, v in c.items()}
            c["region"] = name
            out.append(c)
        print(f"{name} {len(d.get('DATA', []))}곳")
        time.sleep(0.5)
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "centers_raw.json")
    json.dump({"fetched": time.strftime("%Y-%m-%d"), "centers": out}, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"합계 {len(out)}곳 → {path}")

if __name__ == "__main__":
    main()
