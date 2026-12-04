"""AgentDB（TDSQL-C MySQL AI 能力）测试框架。

封装 cynosdb 2019-01-07 相关接口，统一处理异步任务状态机。

关键事实（来自官方文档 + 实测）：
- 仅 ap-guangzhou 支持，可用区 ap-guangzhou-agentdb
- 异步接口：CreateWorkspace / CreateWorkspaceBranch / DeleteWorkspace
  只有最外层 Status == "done" 才算成功，结果在 Result 字段
- AgentDB 实例不支持 IsolateInstance，必须用 DeleteWorkspace
"""
from __future__ import annotations

import os
import time
from typing import Any

from tencentcloud.common import credential
from tencentcloud.common.common_client import CommonClient
from tencentcloud.common.exception.tencent_cloud_sdk_exception import TencentCloudSDKException
from tencentcloud.common.profile.client_profile import ClientProfile
from tencentcloud.common.profile.http_profile import HttpProfile

REGION = "ap-guangzhou"
AGENTDB_ZONE = "ap-guangzhou-agentdb"
ASYNC_DONE = "done"


class AgentDBError(Exception):
    pass


def _client(endpoint: str, service: str, version: str) -> CommonClient:
    cred = credential.Credential(
        os.environ["TENCENTCLOUD_SECRET_ID"], os.environ["TENCENTCLOUD_SECRET_KEY"]
    )
    prof = ClientProfile(httpProfile=HttpProfile(endpoint=endpoint))
    return CommonClient(service, version, cred, REGION, profile=prof)


class AgentDB:
    """cynosdb 客户端薄封装。"""

    def __init__(self) -> None:
        self._c = _client("cynosdb.tencentcloudapi.com", "cynosdb", "2019-01-07")

    def call(self, action: str, payload: dict[str, Any] | None = None) -> dict:
        """调用接口，失败抛 AgentDBError（保留原始错误码便于判定）。"""
        try:
            return self._c.call_json(action, payload or {}).get("Response", {})
        except TencentCloudSDKException as exc:
            raise AgentDBError(f"[{exc.code}] {exc.message}") from exc

    # ---------------------------------------------------------------- 查询

    def describe_clusters(self, limit: int = 50) -> dict:
        return self.call("DescribeClusters", {"Limit": limit})

    def describe_zones(self) -> dict:
        """列举可用区，用于判断是否存在 IsSupportAgentDb=1 的专区。"""
        return self.call("DescribeZones", {})

    def find_agentdb_zones(self) -> list[tuple[str, str]]:
        """返回所有支持 AgentDB 的 (Region, Zone)。空列表说明专区未开放。"""
        r = self.describe_zones()
        out = []
        for reg in (r.get("RegionSet") or r.get("ZoneSet") or []):
            region = reg.get("Region")
            for z in (reg.get("ZoneSet") or reg.get("Zones") or []):
                if z.get("IsSupportAgentDb") == 1:
                    out.append((region, z.get("Zone")))
        return out

    def resources_by_deal(self, deal_names: list[str]) -> dict:
        """按订单号查集群 ID（文档明确 ClusterIds 字段已废弃，须用本接口）。"""
        return self.call("DescribeResourcesByDealName", {"DealNames": deal_names})

    def cluster_detail(self, cluster_id: str) -> dict:
        return self.call("DescribeClusterDetail", {"ClusterId": cluster_id}).get("Detail") or {}

    def describe_workspace(self, cluster_id: str) -> dict:
        return self.call("DescribeWorkspace", {"ClusterId": cluster_id})

    def describe_family(self, cluster_id: str) -> dict:
        """主实例 + 全部子分支。Members 中按 WorkspaceId 区分。"""
        return self.call("DescribeWorkspaceFamily", {"ClusterId": cluster_id})

    def wait_cluster(self, cluster_id: str, *, want: str = "running", timeout: float = 1800,
                     interval: float = 15) -> dict:
        deadline = time.time() + timeout
        last = {}
        while time.time() < deadline:
            last = self.cluster_detail(cluster_id)
            if last.get("Status") == want:
                return last
            if last.get("Status") in ("creating_failed", "isolated"):
                raise AgentDBError(f"集群进入终态 {last.get('Status')}")
            time.sleep(interval)
        raise AgentDBError(f"等待集群 {want} 超时，最后状态 {last.get('Status')}")

    # ---------------------------------------------------------------- 异步

    def describe_operation(self, operation_id: int) -> dict:
        return self.call("DescribeOperation", {"OperationId": operation_id})

    def wait_operation(self, operation_id: int, *, timeout: float = 1800,
                       interval: float = 8) -> dict:
        """轮询到 Status=done；failed 则抛错。返回完整 Response（含 Result）。"""
        deadline = time.time() + timeout
        last: dict = {}
        while time.time() < deadline:
            last = self.describe_operation(operation_id)
            status = last.get("Status")
            if status == ASYNC_DONE:
                return last
            if status == "failed":
                raise AgentDBError(f"任务失败: {last.get('ErrorMessage')}")
            time.sleep(interval)
        raise AgentDBError(f"任务 {operation_id} 超时，最后状态 {last.get('Status')}")

    # ---------------------------------------------------------------- 变更

    def create_clusters(self, *, vpc_id: str, subnet_id: str, cpu: int = 2, memory: int = 4,
                        password: str | None = None, zone: str = AGENTDB_ZONE) -> dict:
        """创建 AgentDB 主实例。AgentDB 专区仅支持预置资源 + 按量 + 系列 2.0。"""
        return self.call("CreateClusters", {
            "Zone": zone,
            "VpcId": vpc_id,
            "SubnetId": subnet_id,
            "DbType": "MYSQL",
            "DbVersion": "8.0",
            "DbMode": "NORMAL",
            "Cpu": cpu,
            "Memory": memory,
            "InstanceCount": 1,
            "PayMode": 0,
            "AdminPassword": password or os.environ.get("AGENTDB_PASSWORD", "AgentDB@Test2026"),
        })

    def create_workspace(self, cluster_id: str, capacity_gib: int | None = None) -> dict:
        """开通 AI 缓存（异步）。开通后不可关闭。

        CapacityGiB：不传默认 500；0 表示不限制；正数不得小于 100。
        """
        payload: dict[str, Any] = {"ClusterId": cluster_id}
        if capacity_gib is not None:
            payload["CapacityGiB"] = capacity_gib
        return self.call("CreateWorkspace", payload)

    def create_branch(self, *, source_workspace_id: int, name: str) -> dict:
        """基于主实例创建工作区子分支（异步）。"""
        return self.call("CreateWorkspaceBranch", {
            "Source": {"Type": "branch", "WorkspaceId": source_workspace_id},
            "WorkspaceName": name,
        })

    def delete_workspace(self, *, cluster_id: str, workspace_id: int, vol_uuid: str,
                         is_main: bool = False) -> dict:
        """删除工作区/分支（异步）。AgentDB 用它代替 IsolateInstance。

        实测必传：ClusterId、WorkspaceId、DeleteMetaInstance、Force、ExpectedVolUuid
        （ExpectedVolUuid 用于防止误删卷，取自 DescribeWorkspace）。
        """
        payload: dict[str, Any] = {
            "ClusterId": cluster_id,
            "WorkspaceId": workspace_id,
            "DeleteMetaInstance": True,
            "Force": True,
            "ExpectedVolUuid": vol_uuid,
        }
        if is_main:
            payload["IsMainWorkspace"] = True
        return self.call("DeleteWorkspace", payload)

    def isolate_instance(self, cluster_id: str, instance_ids: list[str]) -> dict:
        """普通实例隔离（AgentDB 会拒绝，用于兼容性反例验证）。"""
        return self.call("IsolateInstance", {
            "ClusterId": cluster_id, "InstanceIdList": instance_ids,
        })