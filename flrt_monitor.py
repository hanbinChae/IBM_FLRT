#!/usr/bin/env python3
"""IBM FLRT 데이터(apar / aix / fw) 변경 감시 및 알림.

- apar: https://esupport.ibm.com/customercare/flrt/doc?page=aparJSON (보안/HIPER APAR)
- aix, fw: liteTable (AIX 지원 일정, 펌웨어 지원 일정)

실행할 때마다 데이터를 받아 직전 스냅샷과 비교합니다.
추가, 삭제, 변경이 있으면 설정된 채널(콘솔, 로그, Webhook, 이메일)로 알립니다.
실행 후 dashboard.html 을 갱신합니다. 하루 1회 실행을 가정합니다(cron 또는 Windows 작업 스케줄러).
"""
import argparse
import json
import logging
import os
import re
import smtplib
import sys
import time
import urllib.request
from datetime import datetime, timedelta
from email.message import EmailMessage
from pathlib import Path

import flrt_dashboard

BASE_DIR = Path(__file__).resolve().parent
LITE_URL = "https://esupport.ibm.com/customercare/flrt/liteTable?prodKey={}&format=json"
APAR_URL = "https://esupport.ibm.com/customercare/flrt/doc?page=aparJSON"


def apar_key(r):
    """aparNo 는 중복이 많아(1,679건 중 고유 1,162개) 여러 필드를 합쳐 키로 씁니다."""
    return "|".join([r["product"], r["type"], r["aparNo"], r["issued"],
                     ",".join(sorted(r["versions"])), r["apAbstract"]])


# 소스 이름 -> (URL, 응답에서 레코드 목록 추출, 레코드 키 함수)
SOURCES = {
    "apar": (APAR_URL, lambda d: d, apar_key),
    "aix": (LITE_URL.format("aix"), lambda d: d["results"], lambda r: r["input"]),
    "fw": (LITE_URL.format("fw"), lambda d: d["results"], lambda r: r["input"]),
}

DEFAULT_CONFIG = {
    "products": ["apar", "aix", "fw"],
    "snapshot_dir": "snapshots",
    "log_file": "flrt_monitor.log",
    "history_file": "history.json",
    "state_file": "state.json",
    "dashboard_file": "dashboard.html",
    # 비교에서 제외할 필드. URL 필드는 변경이 잦아 기본 제외합니다.
    "ignore_fields": ["inputurl", "updateurl", "upgradeurl"],
    "max_lines_in_alert": 60,
    # history.json 보관 일수. 이보다 오래된 이력은 실행할 때 정리합니다. 0 이하면 정리하지 않습니다.
    "history_keep_days": 90,
    # Slack / Teams / Discord 등 {"text": "..."} 형식을 받는 Webhook URL. 빈 값이면 사용 안 함.
    "webhook_url": "",
    "email": {
        "enabled": False,
        "smtp_host": "",
        "smtp_port": 587,
        "use_starttls": True,
        "username": "",
        "password_env": "FLRT_SMTP_PASSWORD",
        "from": "",
        "to": [],
    },
}

TYPE_LABEL = {"added": "추가", "removed": "삭제", "changed": "변경"}


def load_config(path):
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if path.exists():
        user = json.loads(path.read_text(encoding="utf-8"))
        email = user.pop("email", {})
        cfg.update(user)
        cfg["email"].update(email)
    # 비밀값은 저장소에 두지 않고 환경변수(GitHub Secrets)로 받습니다.
    cfg["webhook_url"] = os.environ.get("FLRT_WEBHOOK_URL") or cfg["webhook_url"]
    return cfg


def fetch(product, retries=3):
    url, extract, keyf = SOURCES[product]
    last = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "flrt-monitor/1.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            rows = extract(data)
            if not rows:
                raise ValueError("레코드가 비어 있습니다")
            by_key = {}
            for r in rows:
                k = keyf(r)
                while k in by_key:  # 키가 겹치는 극히 드문 경우 데이터가 덮어써지지 않게 함
                    k += "#"
                by_key[k] = r
            return by_key
        except Exception as exc:  # noqa: BLE001
            last = exc
            logging.warning("%s 조회 실패(%d/%d): %s", product, attempt, retries, exc)
            time.sleep(2 * attempt)
    raise RuntimeError(f"{product} 조회 최종 실패: {last}")


def strip(row, ignore):
    return {k: v for k, v in row.items() if k not in ignore}


def diff(old, new, ignore):
    added = [k for k in new if k not in old]
    removed = [k for k in old if k not in new]
    changed = []
    for k in new:
        if k in old:
            o, n = strip(old[k], ignore), strip(new[k], ignore)
            if o != n:
                fields = {f: (o.get(f), n.get(f)) for f in sorted(set(o) | set(n)) if o.get(f) != n.get(f)}
                changed.append((k, fields))
    return added, removed, changed


def label(product, key, row):
    if product == "apar":
        return f"{row['aparNo']} [{row['product']}/{row['type']}] {row['issued']}"
    return key


def brief(product, row, ignore):
    if product == "apar":
        return (f"{row['apAbstract'][:100]} | fixedIn={row['fixedIn']} | reboot={row['reboot']}"
                f" | CVSS max={flrt_dashboard.cvss_max(row) or '-'}")
    return json.dumps(strip(row, ignore), ensure_ascii=False)


def short(v):
    s = repr(v)
    return s if len(s) <= 80 else s[:77] + "..."


def events(product, added, removed, changed, new, old, ignore):
    out = []
    for k in added:
        out.append({"type": "added", "key": label(product, k, new[k]), "detail": brief(product, new[k], ignore)})
    for k in removed:
        detail = brief(product, old[k], ignore) if product == "apar" else f"mtm={old[k].get('mtm', '')}"
        out.append({"type": "removed", "key": label(product, k, old[k]), "detail": detail})
    for k, fields in changed:
        out.append({"type": "changed", "key": label(product, k, new[k]),
                    "detail": ", ".join(f"{f}: {short(a)} -> {short(b)}" for f, (a, b) in fields.items())})
    return out


_CHAIN = re.compile(r"^(update|upgrade): '([^']*)' -> '([^']*)'$")


def compact(evs):
    """같은 실행의 제품 안에서 update/upgrade 가 같은 새 버전을 가리키도록 바뀐 변경을 1건으로 묶습니다.

    새 펌웨어가 나오면 구버전 수십 개의 update/upgrade 대상이 연쇄로 바뀌어 한 번에 수백 건이 기록되므로,
    이력(history)에는 묶어서 남깁니다. 알림 본문은 묶지 않은 원본 이벤트를 씁니다.
    """
    out, groups = [], {}
    for e in evs:
        m = _CHAIN.match(e["detail"]) if e["type"] == "changed" else None
        if not m:
            out.append(e)
            continue
        groups.setdefault((m.group(1), m.group(3)), []).append(e)
    for (field, target), members in groups.items():
        if len(members) == 1:
            out.append(members[0])
            continue
        keys = [m["key"] for m in members]
        sample = ", ".join(keys[:3]) + ("..." if len(keys) > 3 else "")
        out.append({"type": "changed", "key": f"{keys[0]} 외 {len(keys) - 1}건",
                    "detail": f"{field} -> {target!r} ({len(keys)}건: {sample})"})
    return out


def prune(history, keep_days, now):
    """보관 기간(keep_days)이 지난 이력을 제거합니다. keep_days 가 0 이하면 그대로 둡니다."""
    if keep_days <= 0:
        return history
    cutoff = (now - timedelta(days=keep_days)).isoformat(timespec="seconds")
    return [h for h in history if h["time"] >= cutoff]


def describe(product, evs, limit):
    lines = [f"[{product}] {TYPE_LABEL[e['type']]}: {e['key']}  {e['detail']}" for e in evs]
    if len(lines) > limit:
        extra = len(lines) - limit
        lines = lines[:limit] + [f"... 외 {extra}건 (전체는 로그 파일 참고)"]
    return lines


def send_webhook(url, text):
    body = json.dumps({"text": text}).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=30).read()


def send_email(cfg, subject, text):
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = cfg["from"]
    msg["To"] = ", ".join(cfg["to"])
    msg.set_content(text)
    with smtplib.SMTP(cfg["smtp_host"], cfg["smtp_port"], timeout=30) as s:
        if cfg["use_starttls"]:
            s.starttls()
        if cfg["username"]:
            s.login(cfg["username"], os.environ.get(cfg["password_env"], ""))
        s.send_message(msg)


def notify(cfg, subject, text):
    print(f"\n=== {subject} ===\n{text}\n")
    logging.info("%s\n%s", subject, text)
    if cfg["webhook_url"]:
        try:
            send_webhook(cfg["webhook_url"], f"*{subject}*\n{text}")
        except Exception as exc:  # noqa: BLE001
            logging.error("Webhook 전송 실패: %s", exc)
    if cfg["email"]["enabled"]:
        try:
            send_email(cfg["email"], subject, text)
        except Exception as exc:  # noqa: BLE001
            logging.error("이메일 전송 실패: %s", exc)


def run(cfg):
    snap_dir = BASE_DIR / cfg["snapshot_dir"]
    snap_dir.mkdir(exist_ok=True)
    ignore = set(cfg["ignore_fields"])
    all_lines, errors, baselines = [], [], []
    history_path = BASE_DIR / cfg["history_file"]
    state_path = BASE_DIR / cfg["state_file"]
    history = json.loads(history_path.read_text(encoding="utf-8")) if history_path.exists() else []
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    now_str = f"{datetime.now():%Y-%m-%d %H:%M}"

    for product in cfg["products"]:
        snap = snap_dir / f"{product}.json"
        st = state.setdefault(product, {})
        try:
            new = fetch(product)
        except Exception as exc:  # noqa: BLE001
            errors.append(str(exc))
            st["error"] = str(exc)
            continue
        st["error"] = ""
        st["last_check"] = now_str

        if not snap.exists():
            snap.write_text(json.dumps(new, ensure_ascii=False, indent=1), encoding="utf-8")
            baselines.append(f"{product}: {len(new)}건")
            continue

        old = json.loads(snap.read_text(encoding="utf-8"))
        added, removed, changed = diff(old, new, ignore)
        if added or removed or changed:
            evs = events(product, added, removed, changed, new, old, ignore)
            all_lines += describe(product, evs, cfg["max_lines_in_alert"])
            now = datetime.now().isoformat(timespec="seconds")
            history += [{"time": now, "product": product, **e} for e in compact(evs)]
            logging.info("%s: 추가 %d / 삭제 %d / 변경 %d", product, len(added), len(removed), len(changed))
            snap.write_text(json.dumps(new, ensure_ascii=False, indent=1), encoding="utf-8")
        else:
            logging.info("%s: 변경 없음 (%d건)", product, len(new))
            print(f"{product}: 변경 없음 ({len(new)}건)")

    history = prune(history, cfg["history_keep_days"], datetime.now())
    history_path.write_text(json.dumps(history, ensure_ascii=False, indent=1), encoding="utf-8")
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    flrt_dashboard.render(BASE_DIR, cfg, state, history)

    if baselines:
        print("최초 실행: 기준 스냅샷 저장 -> " + ", ".join(baselines))
        logging.info("baseline 저장: %s", baselines)
    if all_lines:
        notify(cfg, f"FLRT 변경 감지 ({datetime.now():%Y-%m-%d %H:%M})", "\n".join(all_lines))
        # GitHub Actions 에서 Issue 본문으로 쓰도록 변경 내용을 파일로도 남깁니다.
        alert_file = os.environ.get("FLRT_ALERT_FILE")
        if alert_file:
            Path(alert_file).write_text("\n".join(all_lines), encoding="utf-8")
    if errors:
        notify(cfg, "FLRT 모니터링 오류", "\n".join(errors))
        return 1
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("-c", "--config", default=str(BASE_DIR / "config.json"))
    args = p.parse_args()
    cfg = load_config(Path(args.config))
    logging.basicConfig(
        filename=BASE_DIR / cfg["log_file"],
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        encoding="utf-8",
    )
    sys.exit(run(cfg))


if __name__ == "__main__":
    main()
