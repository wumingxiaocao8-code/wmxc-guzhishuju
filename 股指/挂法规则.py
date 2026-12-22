"""股指开盘拆锁怎么挂（2026-12-22）：只看「重几倍」，告诉你针那边挂几点。纯计算，不碰行情、不碰浮层。

两边同时挂在昨收价差外面（平多往上、平空往下），「挂几点」= 离昨收价差几点：
  重几倍 = 竞价后立刻能成交的那边，顺着针离昨收价差几档 ÷ 门槛（开盘基础.NEEDLE_GATE：IC、IM 40 档 = 8 点，IF 30 档 = 6 点）。
  IC、IM：没重 → 两边都 2；重 1~2 倍 → 针那边 3；2~3 倍 → 6；3 倍以上 → 8；另一边一律 2，不跟着挪。
  针往上，针那边 = 平多；针往下，针那边 = 平空。
  IF：有没有重都两边 1.5，浮层只写重几倍。
  例外（只有 IC）：针和大盘同向、主力竞价比昨收跳 ≥ 1%、重不到 2 倍 → 「晚60秒」：先别挂，开盘 60 秒后再两边挂 2。
腿2（12-22 他要加回来的）：针和大盘同向（针往上、主力竞价比昨收涨，或针往下、主力跌）就写「腿2」，主力可能接着往那边跑（大盘跳得大时更明显），腿2 没成要赶紧追。
  有重的、针本身够门槛的、晚60秒的才写；有重没写腿2 = 针和大盘反着。只是提醒，挂几点不变，IF 也写。
  跟 竞价判断.leg2_slow（主力动得少）不完全一样：主力往反方向小动一下，那边算腿2、这里不算。
针本身没到门槛一半（IC、IM 4 点，IF 3 点）的不算重：两年回放就是这么算的，改这条要重跑回放。
"""
import math

from 开盘基础 import NEEDLE_GATE

NEAR = {"ic": 2.0, "im": 2.0, "if": 1.5}  # 没重时两边、有重时另一边挂几点
TIERS = ((3, 8.0), (2, 6.0), (1, 3.0))  # 重 ≥ 几倍 → 针那边挂几点
TIER_ON = ("ic", "im")  # 只有这两个按重挂远；IF 挂远没好处
LATE_ON, LATE_JUMP, LATE_BELOW, LATE_SEC = ("ic",), 1.0, 2, 60  # 晚挂：品种、主力跳 ≥ 几 %、重不到几倍、晚几秒
E = 1e-6


def plan(p: str, base, needle, sell, buy, main_close, main_auction, t: float = 0.2) -> dict:
    """p = 品种；base = 昨收价差；needle = 竞价价差；sell / buy = 竞价后立刻能卖 / 立刻能买的价差；
    main_close / main_auction = 主力昨收 / 竞价价。返回 {挂法类, 重, 针那边, 针那边挂, 另一边挂, 挂法, 同向}（同向 = 要写「腿2」；不叫腿2，免得跟判断结果里的「腿2」= 主力合约撞名）。
    挂法类：重 / 空（没重，浮层空白）/ 晚 / ？（算不了，不能当没重）。"""
    if p not in NEEDLE_GATE:
        return {"挂法类": "？", "挂法": "没定门槛"}
    if base is None or not main_close:
        return {"挂法类": "？", "挂法": "没昨收"}
    if needle is None or main_auction is None:
        return {"挂法类": "？", "挂法": "竞价没成交"}
    gate, near = NEEDLE_GATE[p], NEAR[p]
    dev = round((needle - base) / t, 6)
    out = {"针那边": "平多" if dev > 0 else "平空" if dev < 0 else "", "另一边挂": near, "针那边挂": near}
    x = 0.0
    if math.floor(abs(dev) + 0.5) >= gate / 2:
        side = sell if dev > 0 else buy
        if side is None:
            return {"挂法类": "？", "挂法": "盘口缺一边"}
        x = round((side - base) / t, 6) * (1 if dev > 0 else -1) / gate
    heavy = x >= 1 - E
    jump = (main_auction / main_close - 1) * 100
    same = dev * jump > 0  # 针和大盘同向
    out["同向"] = bool(same and (heavy or abs(dev) >= gate - E))
    if (p in LATE_ON and same and abs(jump) >= LATE_JUMP - E and x < LATE_BELOW - E):
        return out | {"同向": True, "挂法类": "晚", "挂法": f"晚{LATE_SEC}秒", "重": math.floor(x * 10 + E) / 10 if heavy else None}
    if not heavy:
        return out | {"挂法类": "空", "挂法": f"两边挂{near:g}", "重": None}
    out |= {"挂法类": "重", "重": math.floor(x * 10 + E) / 10}  # 往下截一位：1.96 写 1.9，不写成 2.0
    if p not in TIER_ON:
        return out | {"挂法": f"两边挂{near:g}"}
    far = next(v for k, v in TIERS if x >= k - E)
    return out | {"针那边挂": far, "挂法": f"{out['针那边']}挂{far:g}"}


def label(h: dict) -> dict:
    """给浮层的一格：{类, 重, 字, 腿2}。"""
    leg2 = "腿2" if h.get("同向") is True else ""
    if h.get("挂法类") == "重":
        return {"类": "重", "重": f"重{h['重']:.1f}", "字": h["挂法"] if h["针那边挂"] != h["另一边挂"] else "", "腿2": leg2}
    return {"类": h.get("挂法类", "？"), "重": "", "字": h.get("挂法", ""), "腿2": leg2}
