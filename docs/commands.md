# 叶衡 · 鲜叶批发检索含水率特征接口字段

`POST /login` 接收 role 和 password，取返回的 token 写入 `Authorization: Bearer <token>`。默认会话一小时。`GET /catalog` 列出请求字段。输入不接受多余字段。`list` 是非空字符串的数组，可为空数组。`dict` 是 JSON 对象。时间值由上游提供，示例按同一业务时间基准重放。

`POST /actions/<命令>` 支持可选的 `Idempotency-Key` 与十进制版本头 `If-Match`。同一角色的请求号不可更换内容，重试返回首次提交的回执。读取最新值请查 `GET /records/<表名>?id=<主键>`。省略 id 返回分页结果，支持 limit、after 偏移和 URL 编码的 where 等值过滤 JSON。`GET /history/<表名>?id=<主键>&after=0` 返回版本序列。`GET /changes?after=0` 返回字段差异，后续传入 cursor。viewer 可查当前记录、历史和变更。

### 鲜叶挂牌

`POST /actions/list_lot`

请求字段为 lot (str)，origin (str)，cultivar (str)，kilos (int)，cents_per_kg (int)，offered (bool)。首字段 `lot` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注原始字段。

常见拒绝代码包括 `bad_lot`、`lot_identity`、`bid_locked`。

```json
{
  "lot": "春12",
  "origin": "西岭",
  "cultivar": "青心",
  "kilos": 120,
  "cents_per_kg": 900,
  "offered": true
}
```

### 测点量纲归一

`POST /actions/sample`

请求字段为 probe (str)，lot (str)，minute (int)，firmware (str)，reading (float)。首字段 `probe` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注pct、quality。

常见拒绝代码包括 `bad_minute`、`late_sample`。

```json
{
  "probe": "P",
  "lot": "春12",
  "minute": 10,
  "firmware": "pct-v1",
  "reading": 75.0
}
```

### 水分保守界

`POST /actions/estimate`

请求字段为 lot (str)，minute (int)。首字段 `lot` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注upper_pct、support、digest、trusted。

常见拒绝代码包括 `unknown_lot`、`estimate_regression`。

```json
{
  "lot": "春12",
  "minute": 11
}
```

### 干物成本检索

`POST /actions/compare`

请求字段为 enquiry (str)，cultivar (str)，origins (list)，dry_kg (int)，minute (int)。首字段 `enquiry` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注ordered_lots、retest、costs、revisions。

常见拒绝代码包括 `bad_demand`、`quote_frozen`。

```json
{
  "enquiry": "U",
  "cultivar": "青心",
  "origins": [
    "西岭"
  ],
  "dry_kg": 28,
  "minute": 12
}
```

### 询采锁价

`POST /actions/bid`

请求字段为 bid_id (str)，enquiry (str)，lot (str)，minute (int)。首字段 `bid_id` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注dry_unit_cents。

常见拒绝代码包括 `not_priced`、`quote_expired`、`price_changed`、`already_held`。

```json
{
  "bid_id": "D",
  "enquiry": "V",
  "lot": "春12",
  "minute": 16
}
```

## 关联写入

`GET /effects/<表名>?id=<主键>&rev=<版本>` 查询同一命令写入的全部行。`before` 为 0 时代表新记录，`superseded` 表示查询时该版本已被后续业务覆盖。
