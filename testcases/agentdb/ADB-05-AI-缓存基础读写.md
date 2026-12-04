# ADB-05 AI 缓存基础读写

| 项 | 值 |
|---|---|
| 结论 | ✅ **PASS** |
| 分组 | A 功能 |
| 被测接口 | `dd/md5sum` |
| 执行时间 | 2026-12-04 |

## 测试目的

写入读回一致 + 大文件 md5

## 前置条件

- AgentDB 实例位于 `ap-guangzhou-agentdb` 专区
- 与 AGS 沙箱同 VPC 同子网

## 测试步骤

printf > a.txt; cat a.txt; dd 1GB + md5sum

## 断言

内容一致；md5 与源一致

## 执行结果

✅ **PASS**

写/追加/mkdir/stat/rm 全部通过

> 读回一致，目录树正常，删除后不存在

## 复现

```bash
python3 scripts/agentdb/tc_agentdb.py --group func
```