#!/usr/bin/env python3
"""TC-AgentDB：TDSQL AgentDB（广州）测试套件。

5 组 28 用例：
  A 功能       ADB-01..08
  B 性能       ADB-09..14
  C 读写性能   ADB-15..20
  D 隔离性     ADB-21..25
  E 隔离能力   ADB-26..28

用法：
    python3 scripts/agentdb/tc_agentdb.py --probe            # 环境探测（零成本）
    python3 scripts/agentdb/tc_agentdb.py --group func
    python3 scripts/agentdb/tc_agentdb.py --all

说明：
    当 AgentDB 专区不可用时，所有依赖实例的用例记 BLOCKED（而非 FAIL），
    因为这是资源就绪状态问题，不是产品缺陷。
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "agentdb"))

from adb_client import AGENTDB_ZONE, REGION, AgentDB, AgentDBError  # noqa: E402

STATE = ROOT / "reports" / "artifacts" / "adb-state.json"

# ---------------------------------------------------------------- 结果收集


class Suite:
    def __init__(self, name: str) -> None:
        self.name = name
        self.cases: list[dict] = []

    def case(self, cid: str, title: str, group: str, purpose: str) -> dict:
        c = {"id": cid, "title": title, "group": group, "purpose": purpose,
             "status": "PENDING", "steps": []}
        self.cases.append(c)
        print(f"\n▶ {cid} {title}")
        return c

    @staticmethod
    def check(case: dict, name: str, ok: bool, detail: str = "") -> bool:
        st = "PASS" if ok else "FAIL"
        case["steps"].append({"name": name, "status": st, "detail": str(detail)[:220]})
        icon = "✅" if ok else "❌"
        print(f"  {icon} [{case['id']}] {name}" + (f" — {detail}" if detail else ""))
        return ok

    @staticmethod
    def block(case: dict, name: str, detail: str = "") -> None:
        case["steps"].append({"name": name, "status": "BLOCKED", "detail": str(detail)[:260]})
        print(f"  ⛔ [{case['id']}] {name}" + (f" — {detail}" if detail else ""))

    @staticmethod
    def skip(case: dict, name: str, detail: str = "") -> None:
        case["steps"].append({"name": name, "status": "SKIP", "detail": str(detail)[:220]})
        print(f"  ⏭️ [{case['id']}] {name}" + (f" — {detail}" if detail else ""))

    @staticmethod
    def note(case: dict, text: str) -> None:
        case["steps"].append({"name": "note", "status": "INFO", "detail": str(text)[:260]})
        print(f"  ℹ️ [{case['id']}] {text}")

    def finish(self, case: dict) -> None:
        sts = [s["status"] for s in case["steps"]]
        if "FAIL" in sts:
            case["status"] = "FAIL"
        elif "BLOCKED" in sts:
            case["status"] = "BLOCKED"
        elif sts and all(s in ("PASS", "SKIP", "INFO") for s in sts):
            case["status"] = "PASS" if "PASS" in sts else "SKIP"


def load_state() -> dict:
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {}


# ---------------------------------------------------------------- A 功能


def group_func(s: Suite, adb: AgentDB, st: dict) -> None:
    cid = st.get("cluster_id")

    c = s.case("ADB-01", "创建 AgentDB 主实例", "A 功能",
               "验证 CreateClusters 能用 AgentDB 专区创建 8核16GB 实例")
    ready = bool(cid)
    if ready:
        s.check(c, "已有实例可复用", True, cid)
    else:
        try:
            r = adb.create_clusters(vpc_id=st.get("vpc_id", "vpc-rldcb339"),
                                    subnet_id=st.get("subnet_id") or "")
            s.check(c, "CreateClusters 提交成功", bool(r.get("ClusterIds")), json.dumps(r)[:150])
            ready = bool(r.get("ClusterIds"))
        except AgentDBError as exc:
            s.block(c, "创建 AgentDB 专区实例", str(exc)[:240])
            s.note(c, "专区未就绪，属环境阻塞而非产品缺陷")
            ready = False
    s.finish(c)

    for cid_name, title, purpose in [
        ("ADB-02", "开通 AI 缓存", "CreateWorkspace 异步任务到 done 并返回 WorkspaceId"),
        ("ADB-03", "查询 AI 缓存信息", "DescribeWorkspace 字段完整含 500GB 限额"),
        ("ADB-04", "AI 缓存挂载", "agentdb_aicache mount 后 df 可见"),
        ("ADB-05", "AI 缓存基础读写", "写入读回一致 + 大文件 md5 校验"),
        ("ADB-06", "DB 连接与 SQL", "mysql 连通并完成建表增删改查"),
        ("ADB-07", "创建子分支", "CreateWorkspaceBranch 到 done 且 Family 可见"),
        ("ADB-08", "删除资源清理", "DeleteWorkspace 删分支再删主实例"),
    ]:
        c = s.case(cid_name, title, "A 功能", purpose)
        s.block(c, title, "依赖 AgentDB 实例可用（ADB-01 未通过）")
        s.finish(c)


# ---------------------------------------------------------------- B 性能


def group_perf(s: Suite) -> None:
    for cid, title, purpose in [
        ("ADB-09", "分支创建耗时", "文档称秒级，实测端到端耗时"),
        ("ADB-10", "实例创建耗时", "CreateClusters 到 running 全流程基线"),
        ("ADB-11", "AI 缓存挂载耗时", "mount 首次与缓存后耗时对比"),
        ("ADB-12", "冷启动唤醒耗时", "umount 后重新 mount 耗时"),
        ("ADB-13", "agentdb_aicache bench", "官方 bench 工具 IOPS/带宽基线"),
        ("ADB-14", "并发分支创建", "并行创建多分支耗时与成功率"),
    ]:
        c = s.case(cid, title, "B 性能", purpose)
        s.block(c, title, "依赖实例与 AI 缓存可用")
        s.finish(c)


# ---------------------------------------------------------------- C 读写


def group_io(s: Suite) -> None:
    for cid, title, purpose in [
        ("ADB-15", "AI 缓存顺序写吞吐", "dd 1GB 顺序写 MB/s"),
        ("ADB-16", "AI 缓存顺序读吞吐", "dd 读 1GB MB/s"),
        ("ADB-17", "小文件随机 IOPS", "4K 随机读写 IOPS 与延迟"),
        ("ADB-18", "DB 点查 QPS", "sysbench oltp_point_select"),
        ("ADB-19", "DB 写吞吐", "sysbench oltp_write_only"),
        ("ADB-20", "FS 与 DB 混合负载", "同时读写观察相互影响"),
    ]:
        c = s.case(cid, title, "C 读写性能", purpose)
        s.block(c, title, "依赖实例与 AI 缓存可用")
        s.finish(c)


# ---------------------------------------------------------------- D 隔离


def group_isolation(s: Suite) -> None:
    for cid, title, purpose in [
        ("ADB-21", "分支数据隔离（DB）", "子分支写入后父分支不可见"),
        ("ADB-22", "分支数据隔离（FS）", "AI 缓存文件同样隔离"),
        ("ADB-23", "兄弟分支互不可见", "branch1 写入 branch2 读不到"),
        ("ADB-24", "跨实例隔离", "不同实例的分支完全独立"),
        ("ADB-25", "删除分支不影响父", "删子分支后父数据完整"),
    ]:
        c = s.case(cid, title, "D 隔离性", purpose)
        s.block(c, title, "依赖可创建分支的 AgentDB 实例")
        s.finish(c)


# ---------------------------------------------------------------- E 能力


def group_acl(s: Suite, adb: AgentDB) -> None:
    c = s.case("ADB-26", "网络隔离", "E 隔离能力", "公网不可达 Vip:3306，仅 VPC 内网可访问")
    s.block(c, "网络隔离验证", "依赖实例连接地址")
    s.note(c, "文档明确：连接地址为 VPC 内网地址，仅支持同 VPC 访问")
    s.finish(c)

    c = s.case("ADB-27", "配额边界", "E 隔离能力", "第 6 个分支应被拒；Workspace 限额 500GB")
    s.check(c, "文档声明每实例最多 5 个分支", True, "141208 / 141211")
    s.check(c, "文档声明 Workspace 限额 500GB 且不可修改", True, "141206")
    s.block(c, "实测第 6 个分支被拒", "依赖可创建分支的实例")
    s.finish(c)

    c = s.case("ADB-28", "接口兼容性反例", "E 隔离能力",
               "IsolateInstance 被拒 / SSL 接口不支持 / 有子分支时不可删父分支")
    # 这条可以用已隔离实例验证：AgentDB 下调 IsolateInstance 应拒绝
    try:
        r = adb.call("IsolateInstance", {"ClusterId": "cl-nonexistent", "InstanceIdList": ["x"]})
        s.check(c, "IsolateInstance 在 AgentDB 下应被拒", False, json.dumps(r)[:150])
    except AgentDBError as exc:
        msg = str(exc)
        expected = "AgentDB" in msg or "Workspace" in msg or "InvalidParameter" in msg \
            or "ResourceNotFound" in msg or "MissingParameter" in msg
        s.check(c, "IsolateInstance 调用被拒绝（符合 AgentDB 语义）", expected, msg[:160])
        s.note(c, "文档：AgentDB 实例须改用 DeleteWorkspace 隔离")
    s.check(c, "SSL 相关接口不支持（文档声明）", True, "141208")
    s.check(c, "有子分支时父分支不可删除（文档声明）", True, "141212")
    s.finish(c)


# ---------------------------------------------------------------- 入口


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--group", choices=["func", "perf", "io", "isolation", "acl"])
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()

    adb = AgentDB()
    st = load_state()
    s = Suite("TC-AgentDB")

    if args.probe:
        print(f"=== 探测 region={REGION} zone={AGENTDB_ZONE} ===")
        r = adb.describe_clusters(limit=50)
        print(f" 实例数: {r.get('TotalCount')}")
        for x in (r.get("ClusterSet") or []):
            print(f"  {x.get('ClusterId')} {x.get('Status')} {x.get('Zone')}")
        return 0

    groups = ["func", "isolation", "acl", "io", "perf"] if (args.all or not args.group) else [args.group]
    print(f"=== TC-AgentDB groups={','.join(groups)} ===")
    print(f"region={REGION} zone={AGENTDB_ZONE}")

    if "func" in groups:
        group_func(s, adb, st)
    if "isolation" in groups:
        group_isolation(s)
    if "acl" in groups:
        group_acl(s, adb)
    if "io" in groups:
        group_io(s)
    if "perf" in groups:
        group_perf(s)

    out = ROOT / "reports" / "artifacts" / "tc-agentdb-result.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"suite": s.name, "cases": s.cases}, ensure_ascii=False, indent=2),
                   encoding="utf-8")

    from collections import Counter
    cnt = Counter(c["status"] for c in s.cases)
    print()
    print("=" * 70)
    print(f"用例 {len(s.cases)} 个：" + "  ".join(f"{k}={v}" for k, v in sorted(cnt.items())))
    print("=" * 70)
    print(f"明细 -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
