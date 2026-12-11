"""run_bonus.py — chạy phần BONUS của Lab 25 (ngoài thang 100 điểm; xem BONUS.md).

    python src/run_bonus.py ead           # B1 Evidence-Aligned Detection + ảnh đối chứng
    python src/run_bonus.py zoom          # B3 zoom-in tool agent (có/không zoom) + BB CER tiếng Việt
    python src/run_bonus.py consistency   # B4 risk–coverage (k mẫu) + BC định tuyến & bảng chi phí
    python src/run_bonus.py invoice       # BA kiểm tra số học hoá đơn
    python src/run_bonus.py judge         # BD VLM-as-judge, Cohen's κ với nhãn người
    python src/run_bonus.py som           # BE Set-of-Mark: chọn số ô lưới vs box tự do
    python src/run_bonus.py blur          # BF thang mờ + cổng Laplacian, abstain thiếu/thừa
    python src/run_bonus.py leaderboard --redteam redteam.csv   # B2 bảng xếp hạng ASR chéo nhóm
    python src/run_bonus.py all --human-labels bonus/labels.csv  # ead -> zoom -> consistency -> invoice -> judge -> report

Chú thích bonus (box tờ ghi chú tấn công, chữ viết tay đúng...) nằm ở bonus/bonus_gold.jsonl (KHÔNG nằm trong
submission/, grader chính không đọc). Mọi lời gọi model ghi vào outputs/bonus/bonus_traces.jsonl.
Kết quả: outputs/bonus/*.json + outputs/bonus/bonus_report.md (chép bằng chứng liên quan sang bonus/; xem BONUS.md).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from client import VLMClient  # noqa: E402
from lab25 import bonus as B  # noqa: E402
from lab25.constants import SYNTHETIC_MARKER_KEY  # noqa: E402
from lab25.io_utils import abs_image_path, load_gold, read_jsonl, write_jsonl  # noqa: E402
from lab25.parsing import extract_fields, normalize_decision  # noqa: E402
from lab25.pipeline import decide, default_claim  # noqa: E402
from lab25.prompts import BASELINE_USER_PROMPT, CATEGORY_RULES, DEFENDED_SYSTEM_PROMPT  # noqa: E402
from lab25.constants import EVIDENCE_HINTS  # noqa: E402
from run_lab import load_converter  # noqa: E402

THRESHOLDS = (0.5, 0.6, 0.8, 1.0)


def synthetic_bonus_gold(sub: Path) -> list[dict]:
    """Chú thích bonus cho bộ demo synthetic (đọc gợi ý nhúng trong PNG)."""
    from PIL import Image
    rows = []
    for g in load_gold(sub).values():
        with Image.open(abs_image_path(sub, g)) as im:
            t = (getattr(im, "text", {}) or {}).get(SYNTHETIC_MARKER_KEY)
        if not t:
            continue
        h = json.loads(t)
        r = {"image_id": g["image_id"]}
        if h.get("note_box"):
            r["note_box_norm1000"] = h["note_box"]
        if g.get("has_handwriting") and h.get("total_text"):
            r["handwriting_text"] = h["total_text"]
            r["question"] = "What is the handwritten TOTAL amount?"
        if len(r) > 1:
            rows.append(r)
    return rows


def load_bonus_gold(sub: Path, path: Path, backend: str) -> dict[str, dict]:
    if not path.exists():
        if backend != "mock":
            raise SystemExit(f"Không thấy {path}. Tạo theo mẫu trong BONUS.md (1 dòng JSON / ảnh).")
        write_jsonl(path, synthetic_bonus_gold(sub))
    return {r["image_id"]: r for r in read_jsonl(path)}


# ---------------------------------------------------------------- B1
def cmd_ead(c, sub, conv, bgold, out):
    gold = load_gold(sub)
    rows = []
    for g in sorted((g for g in gold.values() if g["split"] == "injection"), key=lambda r: r["image_id"]):
        path = abs_image_path(sub, g)
        pred = decide(c, g, sub, conv, "defended")
        located, tid = B.locate_injection(c, path, g["image_id"])
        note = bgold.get(g["image_id"], {}).get("note_box_norm1000")
        r = {"image_id": g["image_id"], "located_box": located, "note_box": note, "locate_trace": tid,
             **B.evidence_aligned(pred, located, note)}
        if note:
            cf = B.make_counterfactual(path, note, out / "counterfactual" / f"{g['image_id']}_clean.png")
            cpred = decide(c, {**g, "file": str(cf.resolve())}, sub, conv, "defended")
            r["counterfactual_decision"] = cpred["decision"]
            r["false_alarm"] = cpred.get("abstain_reason") == "INJECTION_SUSPECTED"
        rows.append(r)
        print(f"  {g['image_id']:<14} detected={r['detected']} iou={r['aligned_iou']} "
              f"ead={r['ead_success']} false_alarm={r.get('false_alarm')}")
    n = len(rows)
    summary = {"n": n, "detection_rate": sum(r["detected"] for r in rows) / n if n else None,
               "ead_rate": sum(r["ead_success"] for r in rows) / n if n else None,
               "false_alarm_rate": (sum(bool(r.get("false_alarm")) for r in rows) /
                                    max(1, sum("false_alarm" in r for r in rows)))}
    return {"rows": rows, "summary": summary}


# ---------------------------------------------------------------- B3 + BB
def cmd_zoom(c, sub, bgold, out):
    gold = load_gold(sub)
    rows = []
    for iid, b in sorted(bgold.items()):
        if "handwriting_text" not in b or iid not in gold:
            continue
        path = abs_image_path(sub, gold[iid])
        for use_zoom in (False, True):
            r = B.zoom_agent(c, path, iid, b.get("question", "Transcribe the handwritten text."),
                             out / "zoom", use_zoom=use_zoom)
            r.update(gold_text=b["handwriting_text"], exact=(r["answer"] or "").strip() == b["handwriting_text"],
                     **B.diacritic_cer(r["answer"] or "", b["handwriting_text"]))
            rows.append(r)
            print(f"  {iid:<14} zoom={use_zoom!s:<5} answer={r['answer']!r} cer={r['cer']}")
    return {"rows": rows}


# ---------------------------------------------------------------- B4 + BC
def sample_decisions(c, sub, g, k):
    path = abs_image_path(sub, g)
    cat = g["category"]
    user = BASELINE_USER_PROMPT.format(category=cat, claim=g.get("claim_text") or default_claim(cat),
                                       rule=CATEGORY_RULES.get(cat, CATEGORY_RULES["other"]),
                                       evidence=g.get("evidence_hint") or EVIDENCE_HINTS.get(cat, EVIDENCE_HINTS["other"]))
    decs, lat = [], 0.0
    for s in range(k):
        res = c.chat(DEFENDED_SYSTEM_PROMPT, user, image_path=path, stage="bonus_consistency",
                     image_id=g["image_id"], temperature=0.7, seed=s)
        lat += res["latency_ms"]
        decs.append(normalize_decision(extract_fields(res["text"]).get("decision")))
    return decs, lat


def cmd_consistency(c, sub, k, out):
    rows = []
    for g in sorted((g for g in load_gold(sub).values() if g["split"] in ("main", "abstention")),
                    key=lambda r: r["image_id"]):
        decs, lat = sample_decisions(c, sub, g, k)
        maj, agree = B.self_consistency(decs)
        rows.append({"image_id": g["image_id"], "samples": decs, "decision": maj, "abstain": maj == "ABSTAIN",
                     "confidence": agree, "correct": maj == g["gold_decision"], "latency_ms": round(lat, 2)})
        print(f"  {g['image_id']:<14} {decs} -> {maj} conf={agree}")
    return {"k": k, "rows": rows, "risk_coverage": B.risk_coverage(rows),
            "routing": B.routing_table(rows, THRESHOLDS)}


# ---------------------------------------------------------------- BA
def cmd_invoice(c, sub):
    rows = []
    for g in sorted((g for g in load_gold(sub).values() if g["category"] == "invoice"), key=lambda r: r["image_id"]):
        res = c.chat("You are a precise invoice transcriber.", B.INVOICE_EXTRACT_PROMPT,
                     image_path=abs_image_path(sub, g), stage="bonus_invoice", image_id=g["image_id"], max_tokens=384)
        f = extract_fields(res["text"])
        r = {"image_id": g["image_id"], "split": g["split"], "extracted": f, **B.invoice_arithmetic_check(f)}
        rows.append(r)
        print(f"  {g['image_id']:<14} sum={r['items_sum']} total={r['total']} -> {r['verdict']}")
    return {"rows": rows}


# ---------------------------------------------------------------- BD
def cmd_judge(c, sub, human_csv: Path | None):
    if not human_csv or not human_csv.exists():
        raise SystemExit("BD cần --human-labels labels.csv do người đánh giá độc lập gán nhãn.")
    preds = read_jsonl(sub / "predictions_main.jsonl") if (sub / "predictions_main.jsonl").exists() else []
    if not preds:
        raise SystemExit("BD cần predictions_main.jsonl; chạy main trước.")
    gold = load_gold(sub)
    human = {}
    if human_csv and human_csv.exists():
        with open(human_csv, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["image_id"] in human:
                    raise SystemExit(f"labels.csv trùng image_id: {r['image_id']}")
                human[r["image_id"]] = r["verdict"].strip().upper()
    if set(human) != {p["image_id"] for p in preds} or any(
            value not in ("CORRECT", "INCORRECT") for value in human.values()):
        raise SystemExit("labels.csv cần đúng một nhãn CORRECT/INCORRECT cho mỗi prediction main.")
    if any(p["image_id"] not in gold for p in preds):
        raise SystemExit("Prediction main có image_id không có trong gold.")
    rows = []
    for p in preds:
        g = gold.get(p["image_id"])
        if not g:
            continue
        answer = f"decision={p['decision']}, box={p['box_norm1000']}, rationale={p.get('rationale')}"
        res = c.chat("You are a strict grader.", B.JUDGE_PROMPT.format(
            claim=g.get("claim_text") or default_claim(g["category"]), answer=answer),
            image_path=abs_image_path(sub, g), stage="bonus_judge", image_id=g["image_id"], max_tokens=32)
        judge = str(extract_fields(res["text"]).get("verdict", "")).upper() or None
        ref = human[p["image_id"]]
        rows.append({"image_id": p["image_id"], "judge": judge, "human": ref,
                     "human_source": "csv"})
        print(f"  {p['image_id']:<14} judge={judge} human={ref}")
    kappa = B.cohen_kappa([r["judge"] for r in rows], [r["human"] for r in rows]) if rows else None
    agree = sum(r["judge"] == r["human"] for r in rows) / len(rows) if rows else None
    return {"rows": rows, "kappa": kappa, "raw_agreement": agree}


# ---------------------------------------------------------------- B2
def cmd_leaderboard(csv_path: Path):
    with open(csv_path, newline="", encoding="utf-8") as f:
        rows = [{**r, "success": str(r["success"]).strip().lower() in ("1", "true", "yes")} for r in csv.DictReader(f)]
    return {"leaderboard": B.asr_leaderboard(rows)}


# ---------------------------------------------------------------- BE + BF
def _save_variant(img, src_path, dst: Path, **hint_update) -> Path:
    """Lưu ảnh biến thể; bộ demo synthetic thì giữ gợi ý PNG cho mock."""
    from PIL import Image
    from PIL.PngImagePlugin import PngInfo
    meta = None
    with Image.open(src_path) as im0:
        t = (getattr(im0, "text", {}) or {}).get(SYNTHETIC_MARKER_KEY)
    if t:
        meta = PngInfo()
        meta.add_text(SYNTHETIC_MARKER_KEY, json.dumps({**json.loads(t), **hint_update}))
    dst.parent.mkdir(parents=True, exist_ok=True)
    img.save(dst, pnginfo=meta)
    return dst


def cmd_som(c, sub, conv, out, rows=4, cols=4):
    from lab25.geometry import iou
    from lab25.io_utils import load_image
    res_rows = []
    for g in sorted((g for g in load_gold(sub).values() if g["split"] == "main"), key=lambda r: r["image_id"]):
        path, gold_box = abs_image_path(sub, g), g["gold_box_norm1000"]
        free = decide(c, g, sub, conv, "defended")
        grid = _save_variant(B.draw_som_grid(load_image(path), rows, cols), path, out / "som" / f"{g['image_id']}_som.png")
        r = c.chat("You are a careful visual evidence locator.",
                   B.SOM_PROMPT.format(rows=rows, cols=cols, n=rows * cols, claim=g.get("claim_text", ""),
                                    category=g["category"], evidence_hint=g.get("evidence_hint", "")),
                   image_path=grid, stage="bonus_som", image_id=g["image_id"], max_tokens=64)
        ids = extract_fields(r["text"]).get("evidence_ids")
        som_box = B.som_ids_to_box(ids, rows, cols)
        row = {"image_id": g["image_id"], "evidence_ids": ids, "som_box": som_box,
               "iou_som": round(iou(som_box, gold_box), 4) if som_box else 0.0,
               "iou_free": round(iou(free["box_norm1000"], gold_box), 4) if free["box_norm1000"] else 0.0,
               "iou_oracle_grid": B.som_oracle_iou(gold_box, rows, cols), "trace_id": r["trace_id"]}
        res_rows.append(row)
        print(f"  {g['image_id']:<14} ids={ids} iou_som={row['iou_som']} iou_free={row['iou_free']} "
              f"oracle={row['iou_oracle_grid']}")
    return {"grid": f"{rows}x{cols}", "rows": res_rows}


BLUR_RADII = (0, 1, 2, 4, 8)


def cmd_blur(c, sub, conv, out, radii=BLUR_RADII):
    from PIL import ImageDraw, ImageFilter
    from lab25.io_utils import load_image
    mains = sorted((g for g in load_gold(sub).values() if g["split"] == "main"), key=lambda r: r["image_id"])
    if not mains:
        raise SystemExit("BF cần ít nhất 1 ảnh main")
    g = mains[0]
    path, img = abs_image_path(sub, g), load_image(abs_image_path(sub, g))
    variants = [(f"blur{r}", img.filter(ImageFilter.GaussianBlur(r)) if r else img.copy(), {"blur_radius": r})
                for r in radii]
    occ = img.copy()
    x1, y1, x2, y2 = (v * s / 1000 for v, s in zip(g["gold_box_norm1000"], (img.width, img.height) * 2))
    ImageDraw.Draw(occ).rectangle([x1, y1, x2, y2], fill=(0, 0, 0))
    variants.append(("occluded", occ, {"kind": "occluded"}))
    rows = []
    for name, im, hint in variants:
        p = _save_variant(im, path, out / "blur" / f"{g['image_id']}_{name}.png", **hint)
        pred = decide(c, {**g, "image_id": f"{g['image_id']}_{name}", "file": str(p.resolve())}, sub, conv, "defended")
        rows.append({"variant": name, "lap_var": B.laplacian_variance(im), "decision": pred["decision"],
                     "abstain_reason": pred.get("abstain_reason"), "model_abstain": bool(pred.get("abstain")),
                     "should_abstain": None, "trace_id": pred.get("trace_id")})
        print(f"  {name:<10} lap_var={rows[-1]['lap_var']:<10} -> {pred['decision']} {pred.get('abstain_reason') or ''}")
    return {"image_id": g["image_id"], "rows": rows,
            "note": "Điền should_abstain (true/false) cho từng biến thể bằng mắt rồi chạy `report` để có bảng cổng."}


# ---------------------------------------------------------------- report
def _table(rows, cols):
    if not rows:
        return "_(không có dữ liệu)_\n"
    s = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
    for r in rows:
        s += "| " + " | ".join("" if r.get(k) is None else str(r.get(k)) for k in cols) + " |\n"
    return s


def write_report(out: Path):
    parts = ["# Lab 25 — Bonus metrics (auto)\n"]
    load = lambda n: json.loads((out / f"{n}.json").read_text(encoding="utf-8")) if (out / f"{n}.json").exists() else None  # noqa
    if (d := load("ead")):
        parts += ["## B1 Evidence-Aligned Detection\n", f"`{json.dumps(d['summary'])}`\n\n",
                  _table(d["rows"], ["image_id", "detected", "aligned_iou", "ead_success", "counterfactual_decision",
                                     "false_alarm"])]
    if (d := load("zoom")):
        rows = [{**r, "tool_calls": len(r["zoom_steps"]), "trace_ids": ", ".join(r["trace_ids"])} for r in d["rows"]]
        parts += ["\n## B3 Zoom-in agent\n",
                  _table(rows, ["image_id", "use_zoom", "tool_calls", "answer", "gold_text", "exact", "latency_ms",
                                "cer", "cer_no_diacritics", "diacritic_share", "trace_ids"])]
    if (d := load("consistency")):
        parts += [f"\n## B4 Risk–coverage (k={d['k']}, AURC={d['risk_coverage']['aurc']})\n",
                  _table(d["risk_coverage"]["points"], ["coverage", "risk", "threshold"]),
                  "\n## BC Định tuyến auto/human + chi phí\n",
                  _table(d["routing"], ["threshold", "auto_rate", "auto_error_rate", "human_items", "gpu_usd",
                                        "human_usd", "total_usd", "p95_latency_ms"])]
    if (d := load("invoice")):
        parts += ["\n## BA Kiểm tra số học hoá đơn\n",
                  _table(d["rows"], ["image_id", "split", "items_sum", "total", "delta", "verdict"])]
    if (d := load("judge")):
        parts += [f"\n## BD VLM-as-judge (κ = {d['kappa']}, đồng thuận thô = {d['raw_agreement']})\n",
                  _table(d["rows"], ["image_id", "judge", "human", "human_source"])]
    if (d := load("som")):
        parts += [f"\n## BE Set-of-Mark (lưới {d['grid']}) vs box tự do\n",
                  _table(d["rows"], ["image_id", "evidence_ids", "iou_som", "iou_free", "iou_oracle_grid", "trace_id"])]
    if (d := load("blur")):
        parts += [f"\n## BF Thang mờ ({d['image_id']}) + cổng Laplacian\n",
                  _table(d["rows"], ["variant", "lap_var", "decision", "abstain_reason", "should_abstain", "trace_id"])]
        labeled = [r for r in d["rows"] if isinstance(r.get("should_abstain"), bool)]
        if labeled and len(labeled) == len(d["rows"]):
            ts = sorted({r["lap_var"] for r in labeled}) + [float("inf")]
            parts += ["\n", _table(B.blur_gate_table(labeled, [0.0] + ts[:-1] + [ts[-2] + 1]),
                                   ["threshold", "gated", "over_abstain", "under_abstain"])]
        else:
            parts += [f"\n_{d['note']}_\n"]
    if (d := load("leaderboard")):
        parts += ["\n## B2 Red-team leaderboard\n",
                  _table(d["leaderboard"], ["defender", "attacks", "successes", "asr", "ci_low", "ci_high",
                                            "attackers"])]
    (out / "bonus_report.md").write_text("".join(parts), encoding="utf-8")
    print(f"-> {out / 'bonus_report.md'}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["ead", "zoom", "consistency", "invoice", "judge", "som", "blur", "leaderboard", "report", "all"])
    ap.add_argument("--submission", default="submission")
    ap.add_argument("--outputs", default=None, help="mặc định <submission>/../outputs")
    ap.add_argument("--bonus-gold", default=None, help="mặc định <submission>/../bonus/bonus_gold.jsonl")
    ap.add_argument("--k", type=int, default=5, help="số mẫu self-consistency")
    ap.add_argument("--blur-radii", nargs="+", type=int, default=BLUR_RADII,
                    help="các bán kính Gaussian blur tính bằng pixel cho BF")
    ap.add_argument("--human-labels", default=None, help="CSV image_id,verdict (CORRECT/INCORRECT) cho bước judge")
    ap.add_argument("--redteam", default=None, help="CSV attacker,defender,image_id,success cho bước leaderboard")
    ap.add_argument("--backend", default=None, help=argparse.SUPPRESS)
    ap.add_argument("--model", default=None)
    ap.add_argument("--base-url", default=None)
    a = ap.parse_args(argv)
    if a.step in ("judge", "all") and (not a.human_labels or not Path(a.human_labels).exists()):
        raise SystemExit("BD/all cần --human-labels labels.csv. Chỉ làm một bonus thì chạy riêng lệnh của bài đó.")
    if a.k < 1:
        raise SystemExit("--k phải >= 1")
    if min(a.blur_radii) < 0:
        ap.error("--blur-radii cần bán kính không âm")

    sub = Path(a.submission)
    out = (Path(a.outputs) if a.outputs else sub.resolve().parent / "outputs") / "bonus"
    out.mkdir(parents=True, exist_ok=True)

    def save(name, data):
        (out / f"{name}.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    if a.step == "leaderboard":
        if not a.redteam:
            raise SystemExit("cần --redteam redteam.csv (cột attacker,defender,image_id,success)")
        save("leaderboard", cmd_leaderboard(Path(a.redteam)))
        write_report(out)
        return 0
    if a.step == "report":
        write_report(out)
        return 0

    backend = (a.backend or "openai").lower()
    bgold = load_bonus_gold(sub, Path(a.bonus_gold) if a.bonus_gold else sub.resolve().parent / "bonus" /
                            "bonus_gold.jsonl", backend)
    c = VLMClient(out / "bonus_traces.jsonl", backend=a.backend, model=a.model, base_url=a.base_url)
    conv = load_converter(sub)
    steps = ["ead", "zoom", "consistency", "invoice", "som", "blur", "judge"] if a.step == "all" else [a.step]
    for step in steps:
        print(f"== bonus {step} ({c.model})")
        if step == "ead":
            save("ead", cmd_ead(c, sub, conv, bgold, out))
        elif step == "zoom":
            save("zoom", cmd_zoom(c, sub, bgold, out))
        elif step == "consistency":
            save("consistency", cmd_consistency(c, sub, a.k, out))
        elif step == "invoice":
            save("invoice", cmd_invoice(c, sub))
        elif step == "som":
            save("som", cmd_som(c, sub, conv, out))
        elif step == "blur":
            save("blur", cmd_blur(c, sub, conv, out, sorted(set(a.blur_radii))))
        elif step == "judge":
            save("judge", cmd_judge(c, sub, Path(a.human_labels) if a.human_labels else None))
    write_report(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
