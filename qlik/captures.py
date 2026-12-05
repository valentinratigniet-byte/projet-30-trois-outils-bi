"""Exporte chaque feuille de l'app Qlik en PNG (API reports) dans captures/qlik_*.png."""
import time

from construire import HOTE, RACINE, api, app_id, requests, ENTETE

app = app_id()
for n in (1, 2):  # ponytail: feuille 3 (tableau) plante dans le moteur de rendu des rapports, capture faite à la main
    r = requests.post(f"{HOTE}/api/v1/reports", headers=ENTETE, timeout=60, json={
        "type": "sense-image-1.0",
        "senseImageTemplate": {"appId": app, "visualization": {"id": f"p30-f{n}", "type": "sheet", "widthPx": 1600, "heightPx": 900}},
        "output": {"outputId": "img", "type": "image",
                   "imageOutput": {"outDpi": 96, "outZoom": 1, "outFormat": "png"}}})
    if r.status_code >= 400:
        raise SystemExit(f"feuille {n} : {r.status_code} {r.text[:400]}")
    statut_url = r.headers["Location"]
    for _ in range(60):
        s = requests.get(statut_url, headers=ENTETE, timeout=60).json()
        if s.get("status") in ("done", "failed", "aborted"):
            break
        time.sleep(3)
    if s.get("status") != "done":
        raise SystemExit(f"feuille {n} : {s}")
    url = s["results"][0]["location"]
    (RACINE / "captures" / f"qlik_feuille{n}.png").write_bytes(requests.get(url, headers=ENTETE, timeout=120).content)
    print("feuille", n, "ok")
