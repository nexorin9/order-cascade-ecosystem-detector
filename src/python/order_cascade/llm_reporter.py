"""
LLM叙述性报告生成器

生成医嘱生态图谱叙述报告
"""

import os
import json
from typing import Dict, Any, Optional, List
from datetime import datetime

# 加载 .env 文件中的环境变量
from dotenv import load_dotenv

# 尝试从项目根目录加载 .env 文件
# 项目根目录为 order_cascade 包的上级目录
_order_cascade_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_project_root = os.path.dirname(_order_cascade_dir)
_env_path = os.path.join(_project_root, ".env")
if os.path.exists(_env_path):
    load_dotenv(_env_path)

from .models import AnalysisReport, Breakpoint, Severity


class LLMReporter:
    """LLM报告生成器"""

    DRY_RUN_NARRATIVE = """# 医嘱级联生态图谱叙述报告（DRY-RUN 模式）

## 整体概况

本轮分析共检测到 **N** 个医嘱级联断裂点，涉及 **X** 个科室、**Y** 名患者。

### 断裂类型分布

| 断裂类型 | 数量 | 说明 |
|---------|------|------|
| 开了没做 | A | 医嘱开具后未在合理时间内执行 |
| 做了没回 | B | 检验/检查已执行但无结果回报 |
| 回了没录 | C | 结果已出但未进入后续诊疗环节 |
| 时间倒置 | D | 医嘱执行时间不符合正常顺序 |

### 严重程度分布

| 严重程度 | 数量 | 影响 |
|---------|------|------|
| Critical | E | 可能直接影响DRG分组正确性 |
| High | F | 超过12小时未处理 |
| Medium | G | 超过24小时未处理 |
| Low | H | 超过48小时未处理 |

## 典型问题分析

### 1. 抗生素使用级联断裂

在检测到的案例中，部分科室存在「细菌培养→药敏→调整用药」级联断裂的情况。
这可能导致：
- 抗生素使用不够精准
- 院感风险增加
- DRG分组中「抗菌药物使用」评价指标异常

### 2. 手术级联断裂

术前检查→手术→术后监测的完整流程中，存在以下断裂：
- 术后镇痛泵未及时执行
- 术后并发症监测未按要求完成

### 3. 检查结果回传延迟

影像检查、检验结果回传不及时，影响临床诊断效率。

## 整改建议

1. **加强科室内部流转管理**：建立医嘱执行追踪机制
2. **优化结果回传流程**：缩短检验检查结果回传时间
3. **重点关注Critical级别断裂**：优先处理可能影响DRG分组的断裂点
4. **建立预警机制**：对超过合理等待时间的医嘱进行自动提醒

## 注意事项

本报告为 DRY-RUN 模式生成，实际LLM分析需配置 OPENAI_API_KEY 或 ANTHROPIC_API_KEY。

---

*报告生成时间：{generated_at}*
""".format(generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    def __init__(self, api_key: Optional[str] = None, provider: str = "openai"):
        """
        初始化LLM报告生成器

        Args:
            api_key: API密钥（支持OPENAI_API_KEY或ANTHROPIC_API_KEY）
            provider: LLM提供商 ("openai" 或 "anthropic")
        """
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")
        self.provider = provider

    def generate_narrative_report(
        self,
        report: AnalysisReport,
        dry_run: bool = False
    ) -> str:
        """
        生成叙述性分析报告

        Args:
            report: 分析报告数据
            dry_run: 是否使用dry-run模式（不调用真实API）

        Returns:
            叙述性报告文本
        """
        if dry_run or not self.api_key:
            return self._generate_dry_run_report(report)

        try:
            return self._call_llm_api(report)
        except Exception as e:
            print(f"[WARN] LLM API调用失败: {e}，降级为dry-run模式")
            return self._generate_dry_run_report(report)

    def _generate_dry_run_report(self, report: AnalysisReport) -> str:
        """生成dry-run报告"""
        summary = self._build_summary(report)
        narrative = self.DRY_RUN_NARRATIVE

        # 替换占位符
        narrative = narrative.replace("**N**", str(report.breakpoints_summary.get("total", 0)))
        narrative = narrative.replace("**X**", str(len(set(c.patient_id for c in report.cascades))))

        # 替换各类型数量
        type_map = {
            "A": report.breakpoints_summary.get("by_type", {}).get("no_execution", 0),
            "B": report.breakpoints_summary.get("by_type", {}).get("no_result", 0),
            "C": report.breakpoints_summary.get("by_type", {}).get("no_progression", 0),
            "D": report.breakpoints_summary.get("by_type", {}).get("time_inversion", 0),
        }
        for key, val in type_map.items():
            narrative = narrative.replace(f"**{key}**", str(val))

        # 替换严重程度
        sev_map = {
            "E": report.breakpoints_summary.get("by_severity", {}).get("critical", 0),
            "F": report.breakpoints_summary.get("by_severity", {}).get("high", 0),
            "G": report.breakpoints_summary.get("by_severity", {}).get("medium", 0),
            "H": report.breakpoints_summary.get("by_severity", {}).get("low", 0),
        }
        for key, val in sev_map.items():
            narrative = narrative.replace(f"**{key}**", str(val))

        return narrative

    def _build_summary(self, report: AnalysisReport) -> Dict[str, Any]:
        """构建报告摘要"""
        return {
            "total_patients": report.total_patients,
            "total_orders": report.total_orders,
            "total_cascades": report.total_cascades,
            "breakpoints_summary": report.breakpoints_summary,
            "severity_summary": report.severity_summary,
        }

    def _call_llm_api(self, report: AnalysisReport) -> str:
        """调用LLM API"""
        prompt = self._build_prompt(report)

        if self.provider == "openai":
            return self._call_openai(prompt)
        elif self.provider == "anthropic":
            return self._call_anthropic(prompt)
        else:
            raise ValueError(f"不支持的LLM提供商: {self.provider}")

    def _build_prompt(self, report: AnalysisReport) -> str:
        """构建分析提示词"""
        summary = self._build_summary(report)
        breakpoints_json = json.dumps(
            [bp.to_dict() for bp in self._get_all_breakpoints(report)],
            ensure_ascii=False,
            indent=2
        )

        prompt = f"""你是医院信息科和医保办的分析助手，负责分析医嘱级联断裂情况。

## 分析概要

- 分析患者数：{summary['total_patients']}
- 医嘱总数：{summary['total_orders']}
- 检测到级联数：{summary['total_cascades']}
- 断裂点总数：{summary['breakpoints_summary'].get('total', 0)}

## 断裂点详情（JSON格式）

{breakpoints_json}

## 分析要求

请生成一份叙述性分析报告，包含：
1. 整体概况和主要发现
2. 断裂类型分析（开了没做、做了没回、回了没录、时间倒置）
3. 对DRG分组可能产生的影响
4. 整改建议

报告应该：
- 语言专业但易懂，符合国内医院从业者的阅读习惯
- 使用清单化方式列出重点
- 避免使用「控方/辩方」「有罪推定」等不符合国内合规沟通习惯的表述
- 重点关注Critical和High级别的断裂点
"""
        return prompt

    def _get_all_breakpoints(self, report: AnalysisReport) -> List[Breakpoint]:
        """获取所有断裂点"""
        breakpoints = []
        for cascade in report.cascades:
            breakpoints.extend(cascade.breakpoints)
        return breakpoints

    def _call_openai(self, prompt: str) -> str:
        """调用OpenAI API"""
        try:
            from openai import OpenAI
        except ImportError:
            raise ImportError("请安装 openai 包: pip install openai")

        client = OpenAI(api_key=self.api_key)
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "你是一位专业的医院信息科分析助手。"},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=2000
        )
        return response.choices[0].message.content

    def _call_anthropic(self, prompt: str) -> str:
        """调用Anthropic API"""
        try:
            from anthropic import Anthropic
        except ImportError:
            raise ImportError("请安装 anthropic 包: pip install anthropic")

        client = Anthropic(api_key=self.api_key)
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=2000,
            messages=[
                {"role": "user", "content": prompt}
            ]
        )
        return response.content[0].text
