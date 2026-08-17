# CFTC Public Reporting API 数据框架

该项目通过美国商品期货交易委员会（CFTC）的 Public Reporting Environment
Socrata SODA API 拉取 Commitments of Traders（COT）数据。

当前项目已支持 API 抓取、字段标准化和 MySQL 入库（Raw + Standard 两层）。

## 已实现

- 配置驱动的数据集清单
- Socrata SODA API 分页
- 起止报告日期过滤
- 按报告日期和 Socrata 行 ID 稳定排序
- 429 和 5xx 响应自动重试，并遵循 `Retry-After`
- 可选 Socrata App Token
- 原子写入 JSON Lines；请求中断时不会覆盖已有完整文件
- API 错误和异常响应显式报错

预置数据集：

- Legacy COT - Futures Only
- Disaggregated COT - Futures Only
- Traders in Financial Futures - Futures Only

可在 `datasets.json` 中继续添加其他 CFTC Public Reporting 数据集。

## 安装

```bash
cd /data/quant/projects/CFTC_data
python3 -m venv .venv
./.venv/bin/python -m pip install --upgrade pip
./.venv/bin/python -m pip install -r requirements.txt
```

CFTC 公共数据通常可以匿名访问。较高请求量建议申请 Socrata App Token，并在父目录
`/data/quant/projects/.env` 中设置：

```dotenv
CFTC_APP_TOKEN=your_socrata_app_token
```

如果官方网关对当前服务器返回 HTTP 403，请先配置 App Token，并确认服务器所在网络
允许访问 `publicreporting.cftc.gov`。客户端不会绕过官方访问控制。

其他可选配置：

```dotenv
CFTC_API_BASE_URL=https://publicreporting.cftc.gov/resource
CFTC_PAGE_SIZE=10000
CFTC_REQUEST_TIMEOUT=30
```

## 获取数据

获取指定报告日期范围：

```bash
./.venv/bin/python update_market_data.py \
  --dataset legacy_futures_only \
  --start-date 2024-01-01 \
  --end-date 2024-12-31
```

获取清单中的全部数据集：

```bash
./.venv/bin/python update_market_data.py --dataset all
```

默认输出到 `data/<dataset_name>.jsonl`。也可以指定临时验证目录：

```bash
./.venv/bin/python update_market_data.py \
  --dataset disaggregated_futures_only \
  --start-date 2024-01-01 \
  --end-date 2024-01-31 \
  --output-dir /tmp/cftc-preview
```

每行保存一条 API 原始 JSON 记录，便于下一阶段先核对真实字段，再设计数据库表结构。

## 添加数据集

从 CFTC Public Reporting 数据集页面取得 8 位 Socrata 数据集 ID，并增加：

```json
{
  "my_dataset": {
    "dataset_id": "abcd-1234",
    "date_field": "report_date_as_yyyy_mm_dd",
    "description": "Dataset description"
  }
}
```

数据集 ID 和日期字段会经过格式校验，不会直接接受任意 URL 或查询表达式。

## CFTC COT 原始/标准数据模块

新增的原始及标准化流程示例（默认增量更新）：

```bash
./.venv/bin/python update_database.py --dataset all
```

- `download_cftc.py` 负责 API 下载，支持重试；默认不落地日度 JSON，避免占用磁盘
- `parse_cot.py` 采用别名 + token fallback 的字段映射，计算净持仓和净持仓占比
- `update_database.py` 先写入 `cot_disaggregated_raw`，再 `ON DUPLICATE KEY UPDATE` 到 `cot_disaggregated`
- 默认按数据库中最新 `report_date` 做增量（可配置回看天数），也可指定日期区间或全量刷新
- `schema.sql` 定义 `cot_disaggregated_raw` 与 `cot_disaggregated` 表结构

常用参数：

```bash
# 手动指定日期区间
./.venv/bin/python update_database.py \
  --dataset disaggregated_futures_only \
  --start-date 2024-01-01 \
  --end-date 2024-01-31

# 增量更新但回看 14 天，避免漏修订
./.venv/bin/python update_database.py --dataset all --incremental-lookback-days 14

# 全量刷新（不加日期过滤）
./.venv/bin/python update_database.py --dataset all --full-refresh
```

## 定时更新（美东周五 15:30 + 5 分钟）

CFTC 发布时间对应北京时间（系统时间）为：

- 美东夏令时（EDT）：周六 02:35
- 美东冬令时（EST）：周六 03:35

推荐先赋予脚本执行权限：

```bash
chmod +x /data/quant/projects/CFTC_data/weekly_update.sh
```

再配置两条 cron（覆盖夏令时/冬令时）：

```cron
35 2 * * 6 /data/quant/projects/CFTC_data/weekly_update.sh
35 3 * * 6 /data/quant/projects/CFTC_data/weekly_update.sh
```

说明：脚本使用 upsert，重复执行是幂等的；双时点调度可避免夏令时切换导致漏跑。

## 历史回填（2015年至今）

推荐按年分批回填，降低单次任务体量，便于失败后续跑：

```bash
chmod +x /data/quant/projects/CFTC_data/backfill_from_2015.sh
/data/quant/projects/CFTC_data/backfill_from_2015.sh
```

如果你希望直接在命令行一次性贴入执行，可用：

```bash
cd /data/quant/projects/CFTC_data
for YEAR in $(seq 2015 $(date +%Y)); do
  START_DATE="${YEAR}-01-01"
  END_DATE="${YEAR}-12-31"
  if [ "${YEAR}" = "$(date +%Y)" ]; then
    END_DATE="$(date +%F)"
  fi
  ./.venv/bin/python update_database.py \
    --dataset all \
    --start-date "${START_DATE}" \
    --end-date "${END_DATE}"
done
```

## 测试

测试全部使用模拟 HTTP 响应，不会访问 CFTC API 或数据库：

```bash
./.venv/bin/python -m unittest discover -s tests -v
```
