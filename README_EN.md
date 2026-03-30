# 医嘱级联生态链断裂检测器

**Order Cascade Ecosystem Detector** — Build dependency topology graphs between HIS orders, detect cascade breaks (ordered but not performed, performed but not returned, returned but not recorded), generate order ecosystem maps and LLM narrative analysis reports, helping medical affairs and insurance offices discover cross-system execution gaps and reduce DRG grouping errors and compliance risks.

## 30-Second Demo Storyline

> Medical Affairs Director Zhang notices at the quarterly quality analysis meeting: DRG grouping ambiguity cases increased 12% compared to last quarter. After scanning all hospital HIS data with the "Order Cascade Break Detector":
>
> **Root Cause**: Some antibiotic orders in the Respiratory Department had "order placed → patient discharged" for cultures, causing missing susceptibility results, leading to subsequent medication adjustments that couldn't be mapped to correct DRG principal diagnoses.
>
> **Broken Chain**: Antibiotics (ordered) → Culture (not executed) → Susceptibility (time inversion) → Medication adjustment (no basis)
>
> The system automatically generates a rectification checklist, pushed to responsible departments and the medical insurance office for closed-loop tracking.
>
> **Savings**: One flying inspection's rectification cost (approximately 3 people × 2 weeks of workload), plus avoiding DRG ambiguity causing billing disputes.

## Core Features

- **Order Cascade Extraction**: Automatically extract patient order cascade chains based on parent-child relationships, timing, and order type dependency rules
- **DAG Topology Construction**: Use NetworkX to build order dependency topology graphs, supporting cycle detection and isolated node identification
- **Four Types of Break Detection**:
  - Type 1: Ordered but not performed (executed_at is None and exceeds reasonable wait time)
  - Type 2: Performed but not returned (executed_at exists but result_recorded_at is None)
  - Type 3: Returned but not recorded (result_recorded_at exists but not entered into next dependent order)
  - Type 4: Time inversion (child order time earlier than parent order)
- **LLM Narrative Report**: Call LLM to generate "Order Ecosystem Map Narrative Report" explaining the potential impact of breaks on clinical care and DRG grouping
- **D3.js Visualization**: Interactive topology map display, click nodes to view details
- **Multi-dimensional Filtering**: Filter by department, patient, and break type

## Technical Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         HIS / Order Data Export                      │
│                         (data/sample_orders.json)                    │
└─────────────────────────────────┬─────────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        Python Data Processing Layer                  │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐ │
│  │  simulator.py    │  │ cascade_extractor │  │ graph_builder.py │ │
│  │  Test data gen   │  │ Cascade extractor │  │ DAG topology     │ │
│  └──────────────────┘  └──────────────────┘  └──────────────────┘ │
│                                                                      │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐ │
│  │breakpoint_detect│  │  llm_reporter.py  │  │html_reporter.py │ │
│  │or.py Break det  │  │  LLM report gen  │  │ HTML vis report │ │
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
        │  JSON / Markdown Report │   │   JSON Report + HTML   │
        │  (data/report.json)   │   │   (D3.js Visualization) │
        └───────────────────────┘   └───────────────────────┘
```

### Module Description

| Module | File | Function |
|--------|------|----------|
| Data Models | `models.py` | Order, Cascade, Breakpoint data classes |
| Cascade Extraction | `cascade_extractor.py` | Parent-child relationship + temporal dependency extraction |
| Graph Construction | `graph_builder.py` | NetworkX DAG topology |
| Break Detection | `breakpoint_detector.py` | 4 types of break pattern detection |
| LLM Report | `llm_reporter.py` | OpenAI/Anthropic narrative generation |
| HTML Report | `html_reporter.py` | D3.js visualization HTML |
| Simulator | `simulator.py` | Test data generation |

## Quick Start

### Environment Requirements

- Python 3.10+
- Node.js 18+ (optional, for CLI interface)

### Installation

```bash
# Python dependencies
pip install -r requirements.txt

# Node.js dependencies (optional)
cd src/cli && npm install
```

### Environment Variables

This tool supports using LLM APIs to generate narrative analysis reports. To enable this feature, configure your API key:

```bash
# Copy environment variable template
cp .env.example .env

# Edit .env file and add your API key
# OPENAI_API_KEY=sk-your-key
# or
# ANTHROPIC_API_KEY=sk-ant-your-key
```

**Note**:
- Without API key configuration, the tool automatically uses dry-run mode (outputs preset template report)
- Prefers `OPENAI_API_KEY`, falls back to `ANTHROPIC_API_KEY` if not set
- API keys are only used for generating LLM narrative reports, and do not affect break detection functionality

### Usage Examples

```bash
# Analyze order data (dry-run mode, no LLM calls)
python -m order_cascade analyze --input data/sample_orders.json --output data/report.json --format json --dry-run

# Use real LLM API (requires environment variables)
python -m order_cascade analyze --input data/sample_orders.json --output data/report.json --format json

# Generate HTML visualization report
python -m order_cascade visualize --input data/report.json --output data/report.html

# Use Node.js CLI (optional)
cd src/cli && npx ts-node src/index.ts analyze --input data/sample_orders.json --format json --dry-run

# Filter specific break types
python -m order_cascade analyze --input data/sample_orders.json --breakpoint-type no_execution --dry-run

# Filter specific departments
python -m order_cascade analyze --input data/sample_orders.json --department Respiratory --dry-run

# Filter specific patients
python -m order_cascade analyze --input data/sample_orders.json --patient-id P001 --dry-run
```

### CLI Entry Script

The project provides cross-platform CLI entry scripts that automatically detect Python/Node.js environment and execute corresponding commands:

**Windows (PowerShell):**
```powershell
.\bin\cli.ps1 -Command analyze -InputFile data/sample_orders.json -DryRun
.\bin\cli.ps1 -Command visualize -InputFile data/report.json -Output data/report.html
.\bin\cli.ps1 -Command analyze -InputFile data/sample_orders.json -Department "Respiratory" -DryRun
```

**Unix/Linux/macOS (Bash):**
```bash
./bin/cli.sh analyze --input data/sample_orders.json --dry-run
./bin/cli.sh visualize --input data/report.json --output data/report.html
./bin/cli.sh analyze --input data/sample_orders.json --department Respiratory --dry-run
```

Entry script features:
- Automatically detects Python 3.10+ and Node.js environment
- Automatically installs Python dependencies (pip install -r requirements.txt)
- Automatically installs Node.js dependencies (npm install)
- Supports manual CLI type specification via `-CliType python` or `-CliType node`
- Parameter descriptions:
  - `-Command` (analyze/visualize): CLI command
  - `-InputFile` / `--input`: Input file path
  - `-Output` / `--output`: Output file path
  - `-DryRun` / `--dry-run`: Dry-run mode (no LLM calls)
  - `-BreakpointType` / `--breakpoint-type`: Filter break type
  - `-Department` / `--department`: Filter department
  - `-PatientId` / `--patient-id`: Filter patient ID

## Input Data Format

### JSON Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["orders"],
  "properties": {
    "orders": {
      "type": "array",
      "description": "Order list",
      "items": {
        "type": "object",
        "required": ["id", "patient_id", "doctor_id", "department", "order_type", "order_name", "created_at", "status"],
        "properties": {
          "id": {
            "type": "string",
            "description": "Order unique identifier",
            "example": "ORD001"
          },
          "patient_id": {
            "type": "string",
            "description": "Patient unique identifier",
            "example": "P001"
          },
          "doctor_id": {
            "type": "string",
            "description": "Ordering doctor ID",
            "example": "DOC001"
          },
          "department": {
            "type": "string",
            "description": "Ordering department",
            "example": "Respiratory"
          },
          "order_type": {
            "type": "string",
            "enum": ["examination", "lab", "medication", "surgery", "diagnosis", "nursing", "other"],
            "description": "Order type",
            "example": "medication"
          },
          "order_name": {
            "type": "string",
            "description": "Order name",
            "example": "Antibiotic (Cephalosporin)"
          },
          "parent_order_id": {
            "type": ["string", "null"],
            "description": "Parent order ID (for establishing order chain)",
            "example": null
          },
          "created_at": {
            "type": "string",
            "format": "date-time",
            "description": "Order creation time",
            "example": "2024-01-15T08:00:00"
          },
          "executed_at": {
            "type": ["string", "null"],
            "format": "date-time",
            "description": "Execution time",
            "example": "2024-01-15T08:30:00"
          },
          "result_recorded_at": {
            "type": ["string", "null"],
            "format": "date-time",
            "description": "Result recording time",
            "example": "2024-01-15T10:00:00"
          },
          "status": {
            "type": "string",
            "enum": ["created", "executed", "cancelled", "completed"],
            "description": "Order status",
            "example": "executed"
          }
        }
      }
    }
  }
}
```

### Order Type Description

| order_type | Description | Examples |
|------------|-------------|----------|
| examination | Examination/Test | CT, Ultrasound, ECG |
| lab | Laboratory Test | Blood routine, Urinalysis, Culture |
| medication | Medication | Antibiotics, Painkillers |
| surgery | Surgery/Procedure | Surgery, Puncture |
| diagnosis | Diagnosis | DRG principal diagnosis |
| nursing | Nursing | Nursing level, Special care |
| other | Other | Other types |

## Output Report Examples

### JSON Output Structure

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
    {"department": "Respiratory", "breakpoints": 89},
    {"department": "Cardiology", "breakpoints": 45}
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
          "description": "Ordered but not performed: Bacterial culture not executed"
        }
      ]
    }
  ],
  "graph_data": {
    "nodes": [...],
    "links": [...]
  },
  "llm_narrative": "This batch data analysis found 238 breakpoints among 602 orders across the hospital..."
}
```

### HTML Report

HTML report includes:
- **Statistics Summary Cards**: Patient count, order count, cascade count, total breakpoint count
- **Severity Distribution**: critical/high/medium/low four levels
- **Break Type Distribution**: ordered but not performed/performed but not returned/returned but not recorded/time inversion
- **Top 10 Department Break Rankings**: With progress bars
- **D3.js Interactive Map**: Force-directed graph, supports zoom, drag, node click for details
- **Breakpoint Detail Table**: Sortable, filterable
- **LLM Narrative Report**: Embedded section

## Important Notes

### DRG Compliance Risk Interpretation

1. **Time Inversion (Type 4) is the Highest Risk**
   - Child order time earlier than parent order, violates medical record time logic
   - May be recognized as "principal diagnosis and procedure order abnormality" in DRG grouping, leading to ambiguity groups or misgrouping

2. **Ordered but Not Performed (Type 1) Affects DRG Principal Diagnosis**
   - Antibiotic use without completed culture before administration, causing missing susceptibility results
   - Subsequent medication adjustments cannot be mapped to correct DRG principal diagnosis, possibly causing billing disputes

3. **Performed but Not Returned (Type 2) Causes Billing Mismatch**
   - Tests/examinations executed but results not returned
   - May cause billed items to not match actual diagnosis and treatment, recognized as non-compliant during medical insurance review

4. **Returned but Not Recorded (Type 3) Affects Medical Record Completeness**
   - Results available but not entered into system, affecting front page data of medical records
   - May cause insufficient DRG grouping basis, recognized as ambiguous group

### Usage Recommendations

- **Regular Scanning**: Recommended to run detection on all hospital HIS data monthly or quarterly
- **Focus on Critical Level**: Prioritize processing breakpoints with critical severity
- **Combine with Local DRG Rules**: This tool only provides reference; specific grouping requires combining local DRG policies and actual clinical conditions
- **Coordinate with Medical Records Room**: After discovering breaks, recommended to contact responsible departments and medical records room for verification

### Limitations

- This tool only detects order cascade breaks and cannot replace complete medical record quality control
- LLM narrative reports are AI-generated and for reference only; manual verification is required
- Detection results may have errors due to data quality (timestamp errors, missing data)

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
