"""
医嘱级联生态链断裂检测器 - CLI入口

用法:
    python -m order_cascade analyze --input data/sample_orders.json --output data/report.json --format json
    python -m order_cascade analyze --input data/sample_orders.json --format markdown --dry-run
"""

import argparse
import json
import sys
import os
from datetime import datetime
from typing import List, Optional, Dict, Any

from .models import Order, Cascade, AnalysisReport, OrderType, OrderStatus
from .cascade_extractor import CascadeExtractor
from .graph_builder import GraphBuilder
from .breakpoint_detector import BreakpointDetector
from .llm_reporter import LLMReporter
from .simulator import Simulator
from .html_reporter import HTMLReporter


def load_orders(filepath: str) -> List[Order]:
    """从JSON文件加载医嘱数据"""
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    return [Order.from_dict(item) for item in data]


def save_report(report: AnalysisReport, graph_data: Dict[str, Any], filepath: str) -> None:
    """保存分析报告到JSON文件（含graph_data用于后续可视化）"""
    data = report.to_dict()
    data["graph_data"] = graph_data
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def format_markdown(report: AnalysisReport) -> str:
    """格式化为Markdown"""
    md = f"""# 医嘱级联生态图谱分析报告

## 整体概况

- **分析患者数**: {report.total_patients}
- **医嘱总数**: {report.total_orders}
- **检测到级联数**: {report.total_cascades}
- **断裂点总数**: {report.breakpoints_summary.get('total', 0)}

## 断裂类型分布

"""

    type_names = {
        "no_execution": "开了没做",
        "no_result": "做了没回",
        "no_progression": "回了没录",
        "time_inversion": "时间倒置"
    }

    for bp_type, count in report.breakpoints_summary.get("by_type", {}).items():
        type_name = type_names.get(bp_type, bp_type)
        md += f"- **{type_name}**: {count} 个\n"

    md += "\n## 严重程度分布\n\n"
    severity_names = {
        "critical": "Critical（可能影响DRG分组）",
        "high": "High（超过12小时）",
        "medium": "Medium（超过24小时）",
        "low": "Low（超过48小时）"
    }

    for severity, count in report.breakpoints_summary.get("by_severity", {}).items():
        sev_name = severity_names.get(severity, severity)
        md += f"- **{sev_name}**: {count} 个\n"

    if report.llm_narrative:
        md += f"\n## LLM叙述性分析\n\n{report.llm_narrative}\n"

    md += f"\n---\n*报告生成时间: {report.generated_at.strftime('%Y-%m-%d %H:%M:%S')}*\n"

    return md


def analyze(
    input_path: str,
    output_path: Optional[str] = None,
    output_format: str = "json",
    dry_run: bool = False,
    breakpoint_type: Optional[str] = None,
    patient_id: Optional[str] = None,
    department: Optional[str] = None
) -> tuple:
    """
    执行分析

    Args:
        input_path: 输入医嘱数据文件路径
        output_path: 输出报告文件路径
        output_format: 输出格式 (json/markdown/html)
        dry_run: 是否使用dry-run模式
        breakpoint_type: 筛选断裂类型
        patient_id: 筛选患者ID
        department: 筛选科室

    Returns:
        tuple: (分析报告, 图数据)
    """
    """
    执行分析

    Args:
        input_path: 输入医嘱数据文件路径
        output_path: 输出报告文件路径
        output_format: 输出格式 (json/markdown)
        dry_run: 是否使用dry-run模式
        breakpoint_type: 筛选断裂类型
        patient_id: 筛选患者ID
        department: 筛选科室

    Returns:
        分析报告
    """
    # 加载医嘱数据
    print(f"[INFO] 加载医嘱数据: {input_path}")
    orders = load_orders(input_path)
    print(f"[INFO] 加载了 {len(orders)} 条医嘱")

    # 筛选数据
    if patient_id:
        orders = [o for o in orders if o.patient_id == patient_id]
        print(f"[INFO] 按患者筛选: {patient_id}, 剩余 {len(orders)} 条")

    if department:
        orders = [o for o in orders if o.department == department]
        print(f"[INFO] 按科室筛选: {department}, 剩余 {len(orders)} 条")

    # 提取级联
    print("[INFO] 提取医嘱级联...")
    extractor = CascadeExtractor()
    cascades = extractor.extract_cascades(orders)
    print(f"[INFO] 提取了 {len(cascades)} 个级联")

    # 构建拓扑图
    print("[INFO] 构建DAG拓扑图...")
    builder = GraphBuilder()
    graph = builder.build_graph(cascades, orders)

    # 检测断裂点
    print("[INFO] 检测断裂点...")
    detector = BreakpointDetector()
    all_breakpoints = detector.detect_all_breakpoints(cascades, orders)

    # 按断裂类型筛选
    if breakpoint_type:
        all_breakpoints = [
            bp for bp in all_breakpoints
            if bp.breakpoint_type.value == breakpoint_type
        ]
        print(f"[INFO] 按断裂类型筛选: {breakpoint_type}, 剩余 {len(all_breakpoints)} 个")

    # 将断裂点关联到级联
    cascade_map = {c.id: c for c in cascades}
    for bp in all_breakpoints:
        if bp.cascade_id in cascade_map:
            cascade_map[bp.cascade_id].breakpoints.append(bp)

    # 标记图中的断裂点
    for bp in all_breakpoints:
        builder.mark_breakpoint(bp.from_order_id, bp.to_order_id)

    # 计算统计信息
    breakpoints_summary = detector.get_breakpoints_summary(all_breakpoints)

    # 构建报告
    report = AnalysisReport(
        total_patients=len(set(o.patient_id for o in orders)),
        total_orders=len(orders),
        total_cascades=len(cascades),
        cascades_by_type={},  # TODO: 完善分类统计
        breakpoints_summary=breakpoints_summary,
        severity_summary=breakpoints_summary.get("by_severity", {}),
        cascades=cascades,
    )

    # 生成LLM叙述报告
    if not dry_run:
        print("[INFO] 生成LLM叙述报告...")
        reporter = LLMReporter()
        report.llm_narrative = reporter.generate_narrative_report(report, dry_run=False)
    else:
        print("[INFO] DRY-RUN模式: 使用预设叙述模板")
        reporter = LLMReporter()
        report.llm_narrative = reporter.generate_narrative_report(report, dry_run=True)

    # 获取图数据
    graph_data = builder.to_d3_json()

    # 保存报告（含graph_data用于后续可视化）
    if output_path:
        print(f"[INFO] 保存报告到: {output_path}")
        save_report(report, graph_data, output_path)

    # 生成HTML报告
    if output_format == "html" and output_path:
        print(f"[INFO] 生成HTML报告...")
        html_reporter = HTMLReporter()
        # HTML文件通常以.html结尾
        html_path = output_path if output_path.endswith(".html") else output_path + ".html"
        html_reporter.generate_report(report, graph_data, html_path)
        print(f"[INFO] HTML报告已保存到: {html_path}")

    # 输出摘要
    print("\n" + "=" * 50)
    print("分析完成")
    print("=" * 50)
    print(f"患者数: {report.total_patients}")
    print(f"医嘱数: {report.total_orders}")
    print(f"级联数: {report.total_cascades}")
    print(f"断裂点总数: {breakpoints_summary.get('total', 0)}")
    print("\n断裂类型分布:")
    for bp_type, count in breakpoints_summary.get("by_type", {}).items():
        print(f"  - {bp_type}: {count}")
    print("\n严重程度分布:")
    for severity, count in breakpoints_summary.get("by_severity", {}).items():
        print(f"  - {severity}: {count}")

    return report, graph_data


def main():
    """CLI入口"""
    parser = argparse.ArgumentParser(
        description="医嘱级联生态链断裂检测器"
    )

    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # analyze子命令
    analyze_parser = subparsers.add_parser("analyze", help="分析医嘱数据")
    analyze_parser.add_argument(
        "--input", "-i",
        required=True,
        help="输入医嘱数据文件 (JSON)"
    )
    analyze_parser.add_argument(
        "--output", "-o",
        help="输出报告文件路径"
    )
    analyze_parser.add_argument(
        "--format", "-f",
        choices=["json", "markdown", "html"],
        default="json",
        help="输出格式 (默认: json)"
    )
    analyze_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="使用dry-run模式（不调用LLM API）"
    )
    analyze_parser.add_argument(
        "--breakpoint-type",
        choices=["no_execution", "no_result", "no_progression", "time_inversion"],
        help="筛选断裂类型"
    )
    analyze_parser.add_argument(
        "--patient-id",
        help="筛选患者ID"
    )
    analyze_parser.add_argument(
        "--department",
        help="筛选科室"
    )

    # generate子命令（生成模拟数据）
    generate_parser = subparsers.add_parser("generate", help="生成模拟医嘱数据")
    generate_parser.add_argument(
        "--output", "-o",
        required=True,
        help="输出文件路径"
    )
    generate_parser.add_argument(
        "--patients",
        type=int,
        default=50,
        help="患者数量 (默认: 50)"
    )
    generate_parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="随机种子 (默认: 42)"
    )

    # visualize子命令（从报告JSON生成HTML可视化）
    visualize_parser = subparsers.add_parser("visualize", help="从报告JSON生成HTML可视化")
    visualize_parser.add_argument(
        "--input", "-i",
        required=True,
        help="输入报告JSON文件路径"
    )
    visualize_parser.add_argument(
        "--output", "-o",
        required=True,
        help="输出HTML文件路径"
    )

    args = parser.parse_args()

    if args.command == "analyze":
        report, graph_data = analyze(
            input_path=args.input,
            output_path=args.output,
            output_format=args.format,
            dry_run=args.dry_run,
            breakpoint_type=args.breakpoint_type,
            patient_id=args.patient_id,
            department=args.department
        )

        # 如果指定了markdown格式，输出到stdout
        if args.format == "markdown":
            print(format_markdown(report))
        # 如果指定了json格式但没有输出文件，也输出到stdout供CLI调用
        elif args.format == "json" and not args.output:
            print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
        # HTML格式已在内联处理

    elif args.command == "generate":
        print(f"[INFO] 生成模拟数据: {args.patients} 个患者")
        simulator = Simulator(seed=args.seed)
        orders = simulator.generate_sample_data(num_patients=args.patients)
        simulator.save_to_json(orders, args.output)
        print(f"[INFO] 已保存到: {args.output}")
        print(f"[INFO] 共生成 {len(orders)} 条医嘱")

    elif args.command == "visualize":
        print(f"[INFO] 从报告JSON生成HTML可视化...")
        print(f"[INFO] 读取报告: {args.input}")
        with open(args.input, "r", encoding="utf-8") as f:
            data = json.load(f)
        report_dict = data
        graph_data = data.get("graph_data", {"nodes": [], "links": []})
        report = AnalysisReport.from_dict(report_dict)
        html_reporter = HTMLReporter()
        html_reporter.generate_report(report, graph_data, args.output)
        print(f"[INFO] HTML报告已保存到: {args.output}")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
