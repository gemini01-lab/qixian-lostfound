#!/usr/bin/env python3
"""從 InfinityFree 失物招領板同步待招領物品到 data.json 與 photos/。
抓取失敗時保留舊 data.json 並以非零狀態結束，讓 workflow 顯示警告但不覆蓋好資料。"""
import json, os, sys, urllib.request, http.cookiejar

API = "https://cisian.free.nf/lostfound/api.php"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"}

def fetch(url, opener):
    req = urllib.request.Request(url, headers=UA)
    with opener.open(req, timeout=30) as r:
        return r.read()

def main():
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    data = None
    for url in (API + "?i=1", API):
        try:
            raw = fetch(url, opener)
            parsed = json.loads(raw.decode("utf-8"))
            if isinstance(parsed.get("items"), list):
                data = parsed
                break
            print(f"unexpected payload from {url}: {raw[:200]!r}", file=sys.stderr)
        except Exception as e:
            print(f"fetch failed {url}: {e}", file=sys.stderr)
    if data is None:
        print("SYNC FAILED: keeping existing data.json", file=sys.stderr)
        return 1
    os.makedirs("photos", exist_ok=True)
    keep = set()
    for it in data["items"]:
        photo = it.get("photo") or ""
        if photo:
            name = photo.rsplit("/", 1)[-1]
            keep.add(name)
            dest = os.path.join("photos", name)
            if not os.path.exists(dest):
                try:
                    raw = fetch(photo + "?i=1", opener)
                    if raw[:3] == b"\xff\xd8\xff" or raw[:8] == b"\x89PNG\r\n\x1a\n" or raw[:4] == b"RIFF":
                        with open(dest, "wb") as f:
                            f.write(raw)
                    else:
                        print(f"photo not an image, keep remote URL: {name}", file=sys.stderr)
                except Exception as e:
                    print(f"photo download failed {name}: {e}", file=sys.stderr)
            if os.path.exists(dest):
                it["photo"] = "photos/" + name
    for f in os.listdir("photos"):
        if f not in keep:
            os.remove(os.path.join("photos", f))
    old = None
    if os.path.exists("data.json"):
        try:
            old = json.load(open("data.json", encoding="utf-8"))
        except Exception:
            pass
    if old and old.get("items") == data["items"]:
        print("no change")
        return 0
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"synced {data.get('count')} items")
    return 0

if __name__ == "__main__":
    sys.exit(main())
