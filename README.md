# 医嘱级联生态链断裂检测器

**Order Cascade Ecosystem Detector** — 构建HIS医嘱之间的依赖拓扑图，检测级联断裂（开了没做、做了没回、回了没录），生成医嘱生态图谱和LLM叙述性分析报告，帮助医务科和医保办发现跨系统执行漏洞，减少DRG分组错误和医保合规风险。

## 30秒Demo故事线

> 医务科张科长在季度质量分析会上发现：本季度DRG分组歧义病例较上季度上升12%。通过「医嘱级联断裂检测器」对全院HIS数据扫描后发现：
>
> **根因**：呼吸科部分抗菌药物医嘱「开了培养→患者出院」导致药敏结果缺失，导致后续调整用药无法对应正确DRG主诊。
>
> **断裂链路**：抗生素(开了) → 培养(未执行) → 药敏(时间倒置) → 用药调整(无依据)
>
> 系统自动生成整改清单，推送给责任科室和医保办，追踪闭环。
>
> **节省**：一次飞检的整改成本（约3人×2周工作量），及避免DRG歧义导致的结算争议。

## 核心功能

- **医嘱级联提取**：根据父子关系、时序、医嘱类型依赖规则，自动提取患者医嘱级联链
- **DAG拓扑图构建**：用NetworkX构建医嘱依赖拓扑图，支持环检测、孤立节点识别
- **四类断裂检测**：
  - Type 1：开了没做（executed_at为None且超过合理等待时间）
  - Type 2：做了没回（executed_at存在但result_recorded_at为None）
  - Type 3：回了没录（result_recorded_at存在但未进入下一个依赖医嘱）
  - Type 4：时间倒置（子医嘱时间早于父医嘱）
- **LLM叙述性报告**：调用LLM生成「医嘱生态图谱叙述报告」，说明断裂对临床和DRG分组的潜在影响
- **D3.js可视化**：交互式拓扑图谱展示，点击节点查看详情
- **多维度筛选**：支持按科室、患者、断裂类型筛选

## 技术架构

```
┌─────────────────────────────────────────────────────────────────────┐
│                         HIS / 医嘱数据导出                            │
│                         (data/sample_orders.json)                    │
└─────────────────────────────────┬─────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        Python 数据处理层                              │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐ │
│  │  simulator.py    │  │ cascade_extractor │  │ graph_builder.py │ │
│  │  模拟数据生成     │  │ .py 级联提取器   │  │ DAG拓扑图构建    │ │
│  └──────────────────┘  └──────────────────┘  └──────────────────┘ │
│                                                                      │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐ │
│  │breakpoint_detect│  │  llm_reporter.py  │  │html_reporter.py │ │
│  │or.py 断裂检测   │  │  LLM报告生成     │  │ HTML可视化报告  │ │
│  └──────────────────┘  └──────────────────┘  └──────────────────┘ │
└─────────────────────────────────┬─────────────────────────────────────┘
                                  │
                    ┌─────────────┴─────────────┐
                    ▼                           ▼
        ┌───────────────────────┐   ┌───────────────────────┐
        │  Python CLI (main.py) │   │  Node.js CLI (TypeScript) │
        │  python -m order_cascade│   │  npx ts-node src/index.ts │
        └───────────────────────┘   └───────────────────────┘
                    │                           │
                    ▼                           ▼
        ┌───────────────────────┐   ┌───────────────────────┐
        │  JSON / Markdown 报告 │   │   JSON 报告 + HTML    │
        │  (data/report.json)   │   │   (D3.js 可视化)     │
        └───────────────────────┘   └───────────────────────┘
```

### 模块说明

| 模块 | 文件 | 功能 |
|------|------|------|
| 数据模型 | `models.py` | Order、Cascade、Breakpoint等数据类 |
| 级联提取 | `cascade_extractor.py` | 父子关系+时序依赖提取 |
| 图构建 | `graph_builder.py` | NetworkX DAG拓扑图 |
| 断裂检测 | `breakpoint_detector.py` | 4类断裂模式检测 |
| LLM报告 | `llm_reporter.py` | OpenAI/Anthropic叙述生成 |
| HTML报告 | `html_reporter.py` | D3.js可视化HTML |
| 模拟器 | `simulator.py` | 测试数据生成 |

## 快速开始

### 环境要求

- Python 3.10+
- Node.js 18+ (可选，用于CLI界面)

### 安装

```bash
# Python依赖
pip install -r requirements.txt

# Node.js依赖 (可选)
cd src/cli && npm install
```

### 环境变量配置

本工具支持使用 LLM API 生成叙述性分析报告。如需启用此功能，请配置 API 密钥：

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑 .env 文件，填入您的 API 密钥
# OPENAI_API_KEY=sk-your-key
# 或
# ANTHROPIC_API_KEY=sk-ant-your-key
```

**说明**：
- 不配置 API 密钥时，工具自动使用 dry-run 模式（输出预设模板报告）
- 优先使用 `OPENAI_API_KEY`，如未设置则使用 `ANTHROPIC_API_KEY`
- API 密钥仅用于生成 LLM 叙述报告，不影响断裂检测功能

### 使用示例

```bash
# 分析医嘱数据 (dry-run模式，不调用LLM)
python -m order_cascade analyze --input data/sample_orders.json --output data/report.json --format json --dry-run

# 使用真实LLM API (需配置环境变量)
python -m order_cascade analyze --input data/sample_orders.json --output data/report.json --format json

# 生成HTML可视化报告
python -m order_cascade visualize --input data/report.json --output data/report.html

# 使用Node.js CLI (可选)
cd src/cli && npx ts-node src/index.ts analyze --input data/sample_orders.json --format json --dry-run

# 筛选特定断裂类型
python -m order_cascade analyze --input data/sample_orders.json --breakpoint-type no_execution --dry-run

# 筛选特定科室
python -m order_cascade analyze --input data/sample_orders.json --department 呼吸科 --dry-run

# 筛选特定患者
python -m order_cascade analyze --input data/sample_orders.json --patient-id P001 --dry-run
```

### CLI入口脚本

项目提供了跨平台的CLI入口脚本，可自动检测Python/Node.js环境并执行相应命令：

**Windows (PowerShell):**
```powershell
.\bin\cli.ps1 -Command analyze -InputFile data/sample_orders.json -DryRun
.\bin\cli.ps1 -Command visualize -InputFile data/report.json -Output data/report.html
.\bin\cli.ps1 -Command analyze -InputFile data/sample_orders.json -Department "呼吸科" -DryRun
```

**Unix/Linux/macOS (Bash):**
```bash
./bin/cli.sh analyze --input data/sample_orders.json --dry-run
./bin/cli.sh visualize --input data/report.json --output data/report.html
./bin/cli.sh analyze --input data/sample_orders.json --department 呼吸科 --dry-run
```

入口脚本功能：
- 自动检测Python 3.10+和Node.js环境
- 自动安装Python依赖（pip install -r requirements.txt）
- 自动安装Node.js依赖（npm install）
- 支持通过`-CliType python`或`-CliType node`手动指定CLI类型
- 参数说明：
  - `-Command` (analyze/visualize): CLI命令
  - `-InputFile` / `--input`: 输入文件路径
  - `-Output` / `--output`: 输出文件路径
  - `-DryRun` / `--dry-run`: 干跑模式（不调用LLM）
  - `-BreakpointType` / `--breakpoint-type`: 筛选断裂类型
  - `-Department` / `--department`: 筛选科室
  - `-PatientId` / `--patient-id`: 筛选患者ID

## 输入数据格式

### JSON Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["orders"],
  "properties": {
    "orders": {
      "type": "array",
      "description": "医嘱列表",
      "items": {
        "type": "object",
        "required": ["id", "patient_id", "doctor_id", "department", "order_type", "order_name", "created_at", "status"],
        "properties": {
          "id": {
            "type": "string",
            "description": "医嘱唯一标识",
            "example": "ORD001"
          },
          "patient_id": {
            "type": "string",
            "description": "患者唯一标识",
            "example": "P001"
          },
          "doctor_id": {
            "type": "string",
            "description": "开嘱医生ID",
            "example": "DOC001"
          },
          "department": {
            "type": "string",
            "description": "开嘱科室",
            "example": "呼吸科"
          },
          "order_type": {
            "type": "string",
            "enum": ["examination", "lab", "medication", "surgery", "diagnosis", "nursing", "other"],
            "description": "医嘱类型",
            "example": "medication"
          },
          "order_name": {
            "type": "string",
            "description": "医嘱名称",
            "example": "抗生素（头孢）"
          },
          "parent_order_id": {
            "type": ["string", "null"],
            "description": "父医嘱ID（用于建立医嘱链路）",
            "example": null
          },
          "created_at": {
            "type": "string",
            "format": "date-time",
            "description": "开嘱时间",
            "example": "2024-01-15T08:00:00"
          },
          "executed_at": {
            "type": ["string", "null"],
            "format": "date-time",
            "description": "执行时间",
            "example": "2024-01-15T08:30:00"
          },
          "result_recorded_at": {
            "type": ["string", "null"],
            "format": "date-time",
            "description": "结果记录时间",
            "example": "2024-01-15T10:00:00"
          },
          "status": {
            "type": "string",
            "enum": ["created", "executed", "cancelled", "completed"],
            "description": "医嘱状态",
            "example": "executed"
          }
        }
      }
    }
  }
}
```

### 医嘱类型说明

| order_type | 说明 | 示例 |
|------------|------|------|
| examination | 检查/检验 | CT、B超、心电图 |
| lab | 实验室检验 | 血常规、尿常规、培养 |
| medication | 药品 | 抗生素、止痛药 |
| surgery | 手术/操作 | 手术、穿刺 |
| diagnosis | 诊断 | DRG主诊 |
| nursing | 护理 | 护理等级、特殊护理 |
| other | 其他 | 其他类型 |

## 输出报告示例

### JSON 输出结构

```json
{
  "total_patients": 50,
  "total_orders": 602,
  "total_cascades": 339,
  "cascades_complete": 70,
  "cascades_broken": 269,
  "breakpoints_summary": {
    "total": 238,
    "by_type": {
      "no_execution": 46,
      "no_result": 21,
      "no_progression": 0,
      "time_inversion": 171
    },
    "by_severity": {
      "critical": 232,
      "high": 0,
      "medium": 0,
      "low": 6
    }
  },
  "department_breakdown": [
    {"department": "呼吸科", "breakpoints": 89},
    {"department": "心内科", "breakpoints": 45}
  ],
  "cascades": [
    {
      "id": "C001",
      "patient_id": "P001",
      "root_order_id": "ORD001",
      "depth": 4,
      "links": [
        {"from_order_id": "ORD001", "to_order_id": "ORD002", "link_type": "sequential"}
      ],
      "breakpoints": [
        {
          "id": "BP001",
          "cascade_id": "C001",
          "from_order_id": "ORD002",
          "to_order_id": null,
          "breakpoint_type": "no_execution",
          "severity": "critical",
          "description": "开了没做：细菌培养未执行"
        }
      ]
    }
  ],
  "graph_data": {
    "nodes": [...],
    "links": [...]
  },
  "llm_narrative": "本批次数据分析发现，全院602条医嘱中存在238个断裂点..."
}
```

### HTML报告

HTML报告包含：
- **统计摘要卡片**：患者数、医嘱数、级联数、断裂点总数
- **严重程度分布**：critical/high/medium/low 四级
- **断裂类型分布**：开了没做/做了没回/回了没录/时间倒置
- **科室断裂排行Top10**：带进度条
- **D3.js交互图谱**：力导向图，支持缩放、拖拽、节点点击查看详情
- **断裂点明细表**：可排序、可筛选
- **LLM叙述报告**：嵌入区

## 注意事项

### DRG合规风险解读

1. **时间倒置（Type 4）风险最高**
   - 子医嘱时间早于父医嘱，违反医疗文书时间逻辑
   - 在DRG分组中可能被认定为「主诊与操作顺序异常」，导致歧义组或入错组

2. **开了没做（Type 1）影响DRG主诊**
   - 抗菌药物使用前未完成培养，导致后续药敏结果缺失
   - 调整用药无法对应正确DRG主诊，可能引发结算争议

3. **做了没回（Type 2）导致计费不符**
   - 检验/检查已执行但结果未回传
   - 可能导致已计费项目与实际诊疗不符，医保审核时认定为不合规

4. **回了没录（Type 3）影响病案完整性**
   - 结果已出但未录入系统，影响病案首页数据
   - 可能导致DRG分组依据不充分，被认定为歧义组

### 使用建议

- **定期扫描**：建议每月或每季度对全院HIS数据运行检测
- **重点关注critical级别**：优先处理严重程度为critical的断裂点
- **结合本地DRG规则**：本工具仅提供参考，具体分组需结合当地DRG政策和实际临床情况
- **配合病案室**：发现断裂后建议联系责任科室和病案室核实

### 局限性

- 本工具仅检测医嘱级联断裂，不能替代完整的病案质控
- LLM叙述报告为AI生成，仅供参考，需人工核实
- 检测结果可能因数据质量（时间戳错误、数据缺失）产生误差

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
