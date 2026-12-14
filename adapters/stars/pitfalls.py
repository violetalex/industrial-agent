"""STARS 坑位种子：来自真实 EOR 评价项目的实证缺陷 + 工程经验（已脱敏）。

每条坑位标注来源（practice = 实证确认 / experience = 工程经验归纳），
扫描时按关键字把坑挂到对应 FunctionNode 上，冷启动即有高质量知识库。
"""
from __future__ import annotations

from typing import Dict, List

from agent_kernel.schema import Pitfall


def _p(sev: str, text: str, evidence: str, source: str = "practice") -> Pitfall:
    return Pitfall(severity=sev, text=text, evidence=evidence, source=source)


# —— 关键字级坑位 ——
KEYWORD_PITFALLS: Dict[str, List[Pitfall]] = {
    "*STG": [
        _p(
            "fatal",
            "单位陷阱：在 `*INUNIT *FIELD` 下，`*STG` 的注气速率单位是 ft³/d，不是 Mscf/d。"
            "按 Nm³/d ÷ 28.317（折算到 Mscf/d）填数会少注约 1000 倍，导致「注气无效」的假象。",
            "判别性试验确认：`*STG` 在 `*INUNIT *FIELD` 下单位就是 ft³/d（日志单位行回显一致）。"
            "正解：Nm³→ft³，换算系数 0.0283168。",
        ),
    ],
    "*INUNIT": [
        _p(
            "info",
            "单位体系决定所有速率/产量关键字的单位。`*INUNIT *FIELD` 下气/水速率按 ft³/d 计；"
            "凡「改了一档却几乎没变化」，先查单位与关键字是否被读取，再谈物理。",
            "实证教训：参数写得进 deck ≠ 参数被读对。",
        ),
    ],
    "*CPOR": [
        _p(
            "fatal",
            "关键字名：岩石压缩系数是 `*CPOR`（或 `*CPR`），不是 `*COMPRESSIBILITY`。"
            "写错会报 `'*COMPRESSIBILITY' not known in any Data Entry section`，关键字被忽略。",
            "运行日志：ERROR (INRES) `'*COMPRESSIBILITY' not known ... Keyword will be ignored`。",
        ),
    ],
    "*PERF": [
        _p(
            "warn",
            "WI（井指数）无反应时，先怀疑是不是被体积控制/边界条件盖住，而不是井没生效。",
            "工程经验。",
        ),
        _p(
            "warn",
            "径向网格里「环宽 ≠ 半径」：近井网格环的几何口径要单独核对，"
            "不能把环数当半径。",
            "工程经验。",
        ),
    ],
    "*TINJW": [
        _p(
            "warn",
            "注入量对不上时，先查三处：外边界、`*TINJW` 与饱和温度的关系、层厚。",
            "工程经验。",
        ),
    ],
    "*AQUIFER": [
        _p("warn", "`*AQUIFER` 拒绝均一初压（uniform initial pressure）设置，需用非均一初始压力。", "工程经验。"),
    ],
    "*KVAR": [
        _p("warn", "`*KVAR` 没有方向参数（不区分 K 的 x/y/z 方向），各向异性要另想办法。", "工程经验。"),
    ],
    "*MAXSTEPS": [
        _p(
            "warn",
            "收敛性陷阱：同一工况粗网格 `FATAL ... Too many consecutive timestep cuts`，"
            "细网格却能跑通。「稳定不收敛」这种断言必须绑定网格与 deck 版本。",
            "实证缺陷：同一工况粗网格 FATAL、细网格收敛。",
        ),
    ],
    "*DI": [
        _p(
            "fatal",
            "加密旋钮 ≠ 外径旋钮：径向 deck 若用 `nr`（环数）当「加密」做敏感性，"
            "实际是在「换一个更大的油藏」（外径随 nr 变大），由此得出的结论是伪结论。",
            "实证缺陷：外径随环数 nr 增大，把 nr 当加密旋钮实际在换油藏体积；正解是外区等距补到目标外径、nr 只加密不扩域。",
        ),
    ],
}

# —— 全局（方法学）坑位：挂到合成节点 stars.guidance，并在引导时总是可见 ——
GLOBAL_PITFALLS: List[Pitfall] = [
    _p(
        "fatal",
        "跑批必须判断算例是否正常结束：日志出现 `Stopping end time reached` 才算 OK，"
        "`FATAL ERROR` 判失败，其余判 NO_END。半截结果绝不能当有效数据。",
        "实证缺陷：`Too many consecutive timestep cuts` 的半截结果曾当成有效数据。",
    ),
    _p(
        "warn",
        "单臂收敛 ≠ 差式收敛：两臂各自的离散误差可能在某个网格上恰好抵消，使差式看起来更准。"
        "任何「A 比 B 多 x%」必须用差值本身的加密序列定门槛。",
        "实证缺陷：单臂加密几乎不变，差值却跨数个百分点并翻号。",
    ),
    _p(
        "warn",
        "效应量级由外径（人为边界）支配：注气效应可随外径从 +20% 级变到 −8% 级并翻号。"
        "只能同口径排序，不能给注气效应的定量预测。",
        "实证缺陷。",
    ),
    _p(
        "warn",
        "「跑不动」先当成网格问题查一次，再写成物理结论；补一个缺格要顺手把整行重跑，"
        "否则只看得见「跑通了」，看不见「次序翻了」。",
        "实证教训。",
    ),
]
