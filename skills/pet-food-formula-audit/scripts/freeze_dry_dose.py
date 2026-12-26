#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
冻干浓缩剂量计算器 —— 宠物配方审查核心工具

用途：把"投料比（湿基）"换算成"冻干成品比"，再按日喂量折算每种功能成分的
实际摄入量与剂量（mg/kg 体重），并对照文献有效剂量给出达标判定。

为什么需要：冻干时肉类去水约 77%（干物质仅剩 23-29%），功能粉料几乎不减重
（留存 95-99%），功能成分在成品中被浓缩约 3.4 倍。直接拿投料%当日喂摄入量
会导致结论完全翻转（低估达标项、高估超量项）。

用法：
  # 方式一：命令行传参（单个功能成分快速核算）
  python3 freeze_dry_dose.py --feed 8 --bodyweight 10 \
      --item "葡萄糖胺盐酸盐:1.0:0.99:15:30" --item "虾青素:0.5:0.99:0.3:2.2"

  # 方式二：读取配方 JSON（推荐，支持完整配方）
  python3 freeze_dry_dose.py --recipe recipe.json

  # 方式三：只求某配方的成品得率与浓缩倍数
  python3 freeze_dry_dose.py --recipe recipe.json --yield-only

--item 格式：名称:投料%:干物质留存率:有效剂量下限:有效剂量上限
            后两项（剂量区间）可省略，省略则只算不做判定。

recipe.json 格式：
{
  "name": "关节养护款",
  "feed_g": 8,              // 日喂冻干成品克数
  "bodyweight_kg": 10,      // 动物体重
  "species": "犬",
  "items": [
    {"name": "冻鸡肉",       "pct": 81.73, "retention": 0.23},
    {"name": "葡萄糖胺盐酸盐", "pct": 1.0,   "retention": 0.99, "dose_min": 15, "dose_max": 30},
    {"name": "虾青素",       "pct": 0.03,  "retention": 0.99, "dose_min": 0.3, "dose_max": 2.2}
  ]
}
字段说明：pct=投料百分比；retention=干物质留存率；dose_min/dose_max=文献有效剂量
（mg/kg 体重·日，可选）。肉类留存用 0.23-0.29，粉料用 0.95-0.99。

默认留存率表（可通过 --retention-file 覆盖，或在 JSON 里为每项显式指定 retention）：
  冻鸡肉 0.23 / 冻牛肉 0.25 / 冻鸡肝 0.29 / 冻鱼肉 0.24
  常见粉料 0.95-0.99（氨糖 0.99、软骨素 0.95、胶原 0.95、海藻糖 0.99、
  牛磺酸 0.99、木纤维 0.93、透明质酸钠 0.95、虾青素 0.99、果寡糖 0.95、
  姜黄 0.90、蔓越莓粉 0.95、DL-蛋氨酸 0.99、维E 1.0、迷迭香提取物 0.95）
"""

import argparse
import json
import sys

DEFAULT_RETENTION = {
    "冻鸡肉": 0.23, "冻鸡胸肉": 0.23, "冻牛肉": 0.25, "冻鸡肝": 0.29,
    "冻鱼肉": 0.24, "冻鸡心": 0.28, "冻鸡胗": 0.28,
    "葡萄糖胺盐酸盐": 0.99, "盐酸氨基葡萄糖": 0.99, "胶原蛋白": 0.95,
    "贝(绿唇贻贝)": 0.95, "绿唇贻贝粉": 0.95, "硫酸软骨素": 0.95,
    "海藻糖": 0.99, "牛磺酸": 0.99, "木纤维": 0.93, "竹纤维": 0.93,
    "透明质酸钠": 0.95, "虾青素": 0.99, "果寡糖": 0.95, "姜黄": 0.90,
    "姜黄粉": 0.90, "天然维生素E": 1.0, "迷迭香提取物": 0.95,
    "蔓越莓粉": 0.95, "南瓜籽粉": 0.95, "蓝莓粉": 0.95, "丝兰": 0.95,
    "欧芹粉": 0.92, "DL-蛋氨酸": 0.99, "维生素C": 0.99, "L-抗坏血酸": 0.99,
}


def resolve_retention(item):
    if item.get("retention") is not None:
        return float(item["retention"])
    return DEFAULT_RETENTION.get(item["name"], 0.95)


def compute(recipe, yield_only=False):
    items = recipe["items"]
    feed_g = float(recipe.get("feed_g") or 0)
    bw = float(recipe.get("bodyweight_kg") or 0)
    species = recipe.get("species", "动物")

    # 投料百分比归一（允许近似 100）
    raw_total = sum(float(it["pct"]) for it in items)
    normalized = [dict(it, pct=float(it["pct"]) / raw_total * 100) for it in items]

    # 干物质
    dm = []
    for it in normalized:
        r = resolve_retention(it)
        dm.append((it, it["pct"] * r, r))

    F = sum(d for _, d, _ in dm)  # 成品得率（投料100份 -> F份成品）
    conc = 100.0 / F if F else 0

    print("=" * 72)
    print(f"配方：{recipe.get('name', '未命名')}")
    print(f"投料合计：{raw_total:.2f}%   成品得率：{F:.2f}%   浓缩倍数：{conc:.2f}x")
    if feed_g:
        print(f"日喂冻干成品：{feed_g} g   体重：{bw} kg   动物：{species}")
    print("=" * 72)

    if yield_only:
        return

    print(f"{'物料':<16}{'投料%':>8}{'成品%':>8}{'日摄入mg':>11}{'剂量mg/kg':>12}  判定")
    print("-" * 72)
    for it, dry, r in dm:
        fp = dry / F * 100 if F else 0
        intake = feed_g * fp / 100 * 1000 if feed_g else 0
        dmin = it.get("dose_min")
        dmax = it.get("dose_max")
        dose = intake / bw if (bw and dmin is not None) else None
        jud = ""
        if dose is not None and dmin is not None and dmax is not None:
            lo, hi = float(dmin), float(dmax)
            jud = "达标 OK" if lo <= dose <= hi else ("偏高 HIGH" if dose > hi else "偏低 LOW")
        elif dose is not None and dmin is not None:
            jud = "达标 OK" if dose >= float(dmin) else "偏低 LOW"
        dose_s = f"{dose:.2f}" if dose is not None else ""
        print(f"{it['name']:<16}{it['pct']:>8.2f}{fp:>8.2f}{intake:>11.1f}{dose_s:>12}  {jud}")

    print("-" * 72)
    print("提示：成品得率为估算值，投产前必须用实际设备与物料实测 3 批校正。")


def build_from_cli(args):
    items = []
    for raw in args.item or []:
        parts = raw.split(":")
        if len(parts) < 3:
            print(f"无效的 --item 格式：{raw}", file=sys.stderr)
            sys.exit(1)
        it = {"name": parts[0], "pct": float(parts[1]), "retention": float(parts[2])}
        if len(parts) >= 5:
            it["dose_min"] = float(parts[3])
            it["dose_max"] = float(parts[4])
        elif len(parts) == 4:
            it["dose_min"] = float(parts[3])
        items.append(it)
    return {
        "name": "命令行配方",
        "feed_g": args.feed,
        "bodyweight_kg": args.bodyweight,
        "species": args.species,
        "items": items,
    }


def main():
    ap = argparse.ArgumentParser(description="冻干浓缩剂量计算器")
    ap.add_argument("--recipe", help="配方 JSON 文件路径")
    ap.add_argument("--feed", type=float, default=0, help="日喂冻干成品克数")
    ap.add_argument("--bodyweight", type=float, default=0, help="体重 kg")
    ap.add_argument("--species", default="动物", help="动物种类（犬/猫）")
    ap.add_argument("--item", action="append", help="单项：名称:投料%%:留存率:下限:上限")
    ap.add_argument("--yield-only", action="store_true", help="只输出成品得率与浓缩倍数")
    args = ap.parse_args()

    if args.recipe:
        with open(args.recipe, "r", encoding="utf-8") as f:
            recipe = json.load(f)
        # 命令行参数覆盖 JSON 中的值
        if args.feed:
            recipe["feed_g"] = args.feed
        if args.bodyweight:
            recipe["bodyweight_kg"] = args.bodyweight
        if args.species != "动物":
            recipe["species"] = args.species
    elif args.item:
        recipe = build_from_cli(args)
    else:
        ap.print_help()
        sys.exit(0)

    compute(recipe, yield_only=args.yield_only)


if __name__ == "__main__":
    main()
