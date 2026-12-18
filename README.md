# 金融年报智能问答系统

> NLP 课程实验四（组合）：不训练模型，用「现有模型接口 + 知识库 + 检索 + 约束层」组合搭建的专业金融问答系统。

## 功能概览

- **知识库**：12 家上市公司年度报告 PDF（一心堂、三只松鼠、中兴通讯、中芯国际、再升科技、华胜天成、宁德时代、工业富联、洛阳钼业、海天味业、牧原股份、航天电子），PyMuPDF 解析 → 按段落聚合成 ~420 字原文块 → fastembed（bge-small-zh-v1.5）向量化 → Chroma 持久化向量库（余弦相似度），共 7343 块。
- **意图识别**：8 类意图（金额查询/比率指标/构成分析/趋势分析/对比分析/定义口径/清单盘点/范围外），分层判定：主导关键词直接分流 → 规则打分 → LLM 兜底。
- **四道闸门**：合规（荐股/预测/内幕）、时效（知识库覆盖年度之外拒答）、溯源（检索为空拒答）、置信度（相似度阈值以下拒答）。
- **回答约束**：只用检索到的原文块回答，标注页码出处；原文未披露则明说；五类响应模板（结论/清单/构成/趋势/拒答）。
- **多轮流式**：SSE 流式输出，会话内指代消解（"它/该公司"继承上一轮公司）。
- **降级模式**：未配置大模型接口时，用检索到的原文块做抽取式回答，系统仍可用。

## 快速开始

```bash
# 1. 安装依赖（需要 uv：https://docs.astral.sh/uv/）
uv sync

# 2. 配置大模型接口（可选；不配则进入降级模式）
copy .env.example .env   # 编辑 .env 填入 LLM_API_KEY

# 3. 建库（首次运行；把 data/reports 下 12 份 PDF 向量化）
uv run python scripts/build_index.py

# 4. 启动服务
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
# 浏览器打开 http://127.0.0.1:8000
```

> 说明：年报 PDF 因体积原因不随仓库分发，需自行放入 `data/reports/`（文件名含公司名与年度，如 `中兴通讯2024年年度报告.pdf`）。

## 目录结构

```
app/
  config.py      # 配置（.env / 默认值）
  ingest.py      # PDF 解析、公司名识别、切块
  store.py       # Chroma 向量库 + fastembed 嵌入（持久化失败自动回退内存）
  intent.py      # 意图识别（规则 + LLM 兜底）
  gates.py       # 四道闸门
  templates.py   # 响应模板与提示词组装
  llm.py         # OpenAI 兼容接口封装（同步/流式/分类）
  pipeline.py    # 检索-闸门-生成管线（多轮、流式、降级）
  main.py        # FastAPI 服务
static/index.html  # 前端（对话 + 出处抽屉 + 知识库清单 + 上传识别）
scripts/
  build_index.py   # 建库脚本
  smoke_test.py    # 冒烟测试
  gear_compare.py  # 换档对比实验（建库一次，进程内切档位跑测评集）
  probe_scores.py  # 检索分数探测（调阈值用）
eval/
  eval_set.json    # 测评集（46 条，覆盖 8 类意图）
  run_eval.py      # 测评脚本 -> results.json / results.md
  results.json / results.md   # 测评结果
docs/
  维度组合卡.md
  AI交互记录.md
  换档对比表.md
```

## 测评

```bash
uv run python eval/run_eval.py          # 全量 46 条
uv run python eval/run_eval.py --limit 10
uv run python -X utf8 scripts/gear_compare.py   # 换档对比（温度档需 LLM 接口）
```

判定维度：意图识别准确率、拒答行为正确率、关键词命中率；结果写入 `eval/results.json` 与 `eval/results.md`。

最近一次全量测评（降级模式，无 LLM 接口）：**46/46 通过，意图识别 100%，拒答行为 100%**。

## 接口

| 接口 | 说明 |
|---|---|
| `GET /api/health` | 知识库块数、模型配置状态 |
| `GET /api/manifest` | 知识库清单（公司/年度/块数/页码范围） |
| `POST /api/chat` | SSE 流式问答，body `{question, session_id?}`，事件 meta/delta/done |
| `POST /api/upload` | 附件识别（PDF 判年报可入库；图片提示截图模态未启用） |

## 技术选型（维度组合）

详见 [docs/维度组合卡.md](docs/维度组合卡.md)。核心组合：PDF 附件输入 + 原文块知识形态 + 向量召回为主规则兜底 + 温度 0.1 / 召回 8 块 + 四道闸门全开。