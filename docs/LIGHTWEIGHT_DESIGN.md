# 轻量版产品设计

## 目标

在输出结果不变的基础上，将系统后台从“多业务表+固定解析器”改为：

- 后台投入数据表或文件；
- 大模型完成字段抽取、归一化、异常提示；
- 公式引擎按配置生成指数；
- 前端展示或输出给其他平台。

## 与原 Demo 的区别

| 模块 | 原 Demo | 轻量 Demo |
|---|---|---|
| 数据模型 | 航班表、运单表、ULD表、价格表等多表 | raw_input + normalized_fact 宽事实表 |
| 解析方式 | 每类文件固定解析 | LLM Analyzer 统一抽取 |
| 指数公式 | 代码内计算 | 公式层可配置，后续可迁移 YAML/DB |
| 输出 | Dashboard/API | Dashboard/API/Export JSON |
| 投入成本 | 中等 | 更低，适合快速验证 |

## 适合的落地流程

1. 用户上传 FFM、ULD声明、价格政策、订舱表。
2. LLM Analyzer 识别数据类型。
3. 抽取统一字段：route、weight、chargeable_weight、cargo_type、uld、price 等。
4. 写入 normalized_fact。
5. Formula Engine 生成：运价指数、容量指数、载运率指数、货物结构指数、密度指数、ULD效率指数、综合景气指数。
6. 前端/外部平台调用统一 API。

## 生产环境建议

- LLM只负责“理解和归一化”，不要直接负责最终指数计算。
- 指数公式必须可审计、可版本化。
- 每条抽取结果保留 raw_input_id，便于追溯。
- 关键字段需要置信度和人工复核状态，Demo中暂未展开。
