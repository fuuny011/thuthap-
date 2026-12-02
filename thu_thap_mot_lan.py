import csv
import os
import sys
from datetime import datetime, timezone, timedelta

import requests

API_KEY = os.environ.get("TOMTOM_KEY", "").strip()
FORCE = os.environ.get("FORCE", "0") == "1"
GIOI_HAN_NGAY = 1500  # so dong toi da moi ngay (cau chi)

V52 = (20.85834507725053, 106.32952527028382)
TIEN_CUU = (20.79101655259737, 106.5051393838595)
WP1 = (20.854589499999996, 106.30552127580715)
WP2 = (20.78278067706221, 106.36323696386775)
WP3 = (20.747774698370712, 106.39298635400183)

ROUTES = {
    "CT04": [V52, TIEN_CUU],
    "A_QL37_DT391": [V52, WP1, WP2, WP3, TIEN_CUU],
}

TZ = timezone(timedelta(hours=7))
OUT = "du_lieu_tuyen.csv"
THU = ["Thu 2", "Thu 3", "Thu 4", "Thu 5", "Thu 6", "Thu 7", "Chu nhat"]


def vuot_han_muc(hom_nay):
    if not os.path.exists(OUT):
        return False
    with open(OUT, encoding="utf-8-sig") as f:
        so_dong = sum(1 for r in csv.DictReader(f) if r["ngay"] == hom_nay)
    return so_dong >= GIOI_HAN_NGAY


def fetch(points):
    loc = ":".join(f"{la},{lo}" for la, lo in points)
    url = f"https://api.tomtom.com/maps/orbis/routing/calculateRoute/{loc}/json"
    params = {"apiVersion": 2, "key": API_KEY, "traffic": "live"}
    r = requests.get(url, params=params, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
    route = r.json()["routes"][0]
    legs = [
        {
            "min": round(leg["summary"]["travelTimeInSeconds"] / 60, 2),
            "km": round(leg["summary"]["lengthInMeters"] / 1000, 2),
        }
        for leg in route["legs"]
    ]
    return route["summary"], legs


def write_row(row):
    new_file = not os.path.exists(OUT)
    with open(OUT, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(row.keys()))
        if new_file:
            w.writeheader()
        w.writerow(row)


def main():
    if not API_KEY:
        print("LOI: bien TOMTOM_KEY dang rong. Kiem tra Secrets cua repo.")
        sys.exit(1)

    now = datetime.now(TZ)
    hom_nay = now.strftime("%Y-%m-%d")
    if vuot_han_muc(hom_nay):
        print("Da dat gioi han trong ngay, bo qua.")
        return

    label = "Thu nghiem" if FORCE else "Ca ngay"
    co_loi = False
    for name, pts in ROUTES.items():
        try:
            s, legs = fetch(pts)
            minutes = s["travelTimeInSeconds"] / 60
            km = s["lengthInMeters"] / 1000
            delay = s.get("trafficDelayInSeconds", 0)
            row = {
                "ngay": hom_nay,
                "thu": THU[now.weekday()],
                "gio": now.strftime("%H:%M"),
                "tuyen": name,
                "khung_gio": label,
                "thoi_gian_phut": round(minutes, 2),
                "km": round(km, 2),
                "toc_do_kmh": round(km / (minutes / 60), 2),
                "tre_do_giao_thong_phut": round(delay / 60, 2),
                "thoi_gian_khong_ket_xe_phut": round(
                    (s["travelTimeInSeconds"] - delay) / 60, 2
                ),
            }
            for i, leg in enumerate(legs, 1):
                row[f"doan{i}_phut"] = leg["min"]
                row[f"doan{i}_km"] = leg["km"]
            write_row(row)
            print(now.strftime("%a %H:%M"), name, round(minutes, 1), "phut")
        except Exception as e:
            co_loi = True
            print("LOI", name, e)

    if co_loi:
        sys.exit(1)


if __name__ == "__main__":
    main()