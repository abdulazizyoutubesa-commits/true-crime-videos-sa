"""Uploads approved Studio 11 videos to YouTube. Standard library only. Never prints secrets."""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request

CHANNEL = "UCvKraow7jEUi03_m5tHk7uQ"
UPLOADS = "UUvKraow7jEUi03_m5tHk7uQ"
API = os.environ.get("YT_API", "https://www.googleapis.com/youtube/v3")
UP = os.environ.get("YT_UP", "https://www.googleapis.com/upload/youtube/v3")
TOKEN = os.environ.get("YT_TOKEN", "https://oauth2.googleapis.com/token")
SOURCE = os.environ.get("YT_SOURCE", "https://raw.githubusercontent.com/abdulazizyoutubesa-commits/true-crime-videos-sa/")
WAIT = float(os.environ.get("YT_WAIT", "5"))
access = {"t": "", "end": 0}


class ApiError(Exception):
    def __init__(self, code, reason):
        super().__init__(f"HTTP {code}: {reason}")
        self.code = code


def http(method, url, data=None, headers=None, raw=False):
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            body = r.read()
            return (r.headers, body) if raw else (json.loads(body) if body else {})
    except urllib.error.HTTPError as e:
        text = e.read().decode("utf-8", "replace")
        try:
            err = json.loads(text)["error"]
            reason = err if isinstance(err, str) else err.get("message", "") + " " + ",".join(x.get("reason", "") for x in err.get("errors", []))
        except Exception:
            reason = "unreadable error"
        raise ApiError(e.code, reason) from None


def bearer():
    if time.time() > access["end"] - 120:
        s = json.loads(os.environ["STUDIO11_YT"].strip())
        r = http("POST", TOKEN, urllib.parse.urlencode({**{k: s[k] for k in ("client_id", "client_secret", "refresh_token")}, "grant_type": "refresh_token"}).encode())
        access.update(t=r["access_token"], end=time.time() + int(r.get("expires_in", 3600)))
    return {"Authorization": "Bearer " + access["t"]}


def api(method, path, query, body=None):
    h = {**bearer(), "Content-Type": "application/json"}
    return http(method, f"{API}/{path}?{urllib.parse.urlencode(query)}", json.dumps(body).encode() if body is not None else None, h)


def fetch(url):
    if not url.startswith(SOURCE):
        raise SystemExit("video and thumbnail must come from this repository")
    return http("GET", url, raw=True)[1]


def find(title):
    items = api("GET", "playlistItems", {"part": "snippet", "playlistId": UPLOADS, "maxResults": 50}).get("items", [])
    return next((i["snippet"]["resourceId"]["videoId"] for i in items if i["snippet"]["title"] == title), None)


def upload(v, desc):
    data = fetch(v["video_url"])
    meta = {"snippet": {"title": v["title"], "description": desc, "tags": v.get("tags", []), "categoryId": "10",
                        "defaultLanguage": "ar", "defaultAudioLanguage": "ar"},
            "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}}
    head, _ = http("POST", UP + "/videos?" + urllib.parse.urlencode({"uploadType": "resumable", "part": "snippet,status"}),
                   json.dumps(meta).encode(), {**bearer(), "Content-Type": "application/json; charset=UTF-8",
                                               "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(len(data))}, raw=True)
    where, start = head["Location"], 0
    for attempt in range(6):
        try:
            h = {**bearer(), "Content-Type": "video/mp4"}
            if start:
                h["Content-Range"] = f"bytes {start}-{len(data) - 1}/{len(data)}"
            return http("PUT", where, data[start:], h)["id"]
        except (ApiError, OSError) as e:
            if isinstance(e, ApiError) and e.code < 500:
                raise
            time.sleep(WAIT * 2 ** attempt)
            # ask how much arrived, so that one session never makes two videos
            try:
                req = urllib.request.Request(where, data=b"", method="PUT", headers={**bearer(), "Content-Range": f"bytes */{len(data)}"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    return json.loads(r.read())["id"]
            except urllib.error.HTTPError as q:
                if q.code == 308:
                    got = q.headers.get("Range")
                    start = int(got.split("-")[1]) + 1 if got else 0
                elif q.code < 500:
                    raise ApiError(q.code, "upload session lost") from None
            except OSError:
                pass
    raise SystemExit("upload did not finish")


def publish(v, links):
    desc = v["description"]
    for k, link in links.items():
        desc = desc.replace("{" + k + "}", link)
    if "{" in desc:
        raise SystemExit("a link in the description is not filled in")
    vid = find(v["title"])
    print("already on the channel" if vid else "uploading", "-", v["key"], flush=True)
    vid = vid or upload(v, desc)
    if v.get("thumb_url"):
        try:
            http("POST", UP + "/thumbnails/set?" + urllib.parse.urlencode({"videoId": vid}), fetch(v["thumb_url"]), {**bearer(), "Content-Type": "image/jpeg"})
        except ApiError as e:
            print("::warning::thumbnail not set:", e)
    if v.get("playlist"):
        try:
            seen = api("GET", "playlistItems", {"part": "id", "playlistId": v["playlist"], "videoId": vid}).get("items")
            if not seen:
                api("POST", "playlistItems", {"part": "snippet"}, {"snippet": {"playlistId": v["playlist"], "resourceId": {"kind": "youtube#video", "videoId": vid}}})
        except ApiError as e:
            print("::warning::playlist not updated:", e)
    status = {"privacyStatus": "private" if v.get("publish_at") else v.get("privacy", "public"), "selfDeclaredMadeForKids": False,
              "containsSyntheticMedia": True, "embeddable": True, "license": "youtube"}
    if v.get("publish_at"):
        status["publishAt"] = v["publish_at"]
    done = api("PUT", "videos", {"part": "status"}, {"id": vid, "status": status})["status"]
    print("RESULT", json.dumps({"key": v["key"], "id": vid, "privacy": done["privacyStatus"], "publishAt": done.get("publishAt"), "ai": done.get("containsSyntheticMedia")}), flush=True)
    return "https://youtu.be/" + vid


def main():
    job = json.load(open(sys.argv[1], encoding="utf-8"))
    if not os.environ.get("STUDIO11_YT"):
        raise SystemExit("secret STUDIO11_YT is missing")
    try:
        ok = all(json.loads(os.environ["STUDIO11_YT"].strip()).get(k) for k in ("client_id", "client_secret", "refresh_token"))
    except (ValueError, AttributeError):
        ok = False
    if not ok:
        raise SystemExit("secret STUDIO11_YT does not hold the text that the linking program copied")
    me = api("GET", "channels", {"part": "id", "mine": "true"}).get("items", [])
    if [c["id"] for c in me] != [CHANNEL]:
        raise SystemExit("the key is for another channel; nothing was uploaded")
    print("channel OK", flush=True)
    if job.get("approved") is not True:
        print("not approved: check only")
        return
    links = {}
    for v in job["videos"]:
        links[v["key"]] = publish(v, links)


if __name__ == "__main__":
    try:
        main()
    except ApiError as e:
        raise SystemExit(f"stopped: {e}")
