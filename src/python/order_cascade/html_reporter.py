"""
HTML报告生成器

生成自包含HTML文件，含医嘱级联图谱D3.js可视化、断裂点表格、LLM叙述报告
"""

import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from .models import AnalysisReport, Cascade, Breakpoint, Order


class HTMLReporter:
    """HTML报告生成器"""

    def __init__(self):
        self.type_names = {
            "no_execution": "开了没做",
            "no_result": "做了没回",
            "no_progression": "回了没录",
            "time_inversion": "时间倒置"
        }
        self.severity_names = {
            "critical": "Critical（可能影响DRG分组）",
            "high": "High（超过12小时）",
            "medium": "Medium（超过24小时）",
            "low": "Low（超过48小时）"
        }
        self.order_type_names = {
            "examination": "检验/检查",
            "medication": "药品",
            "surgery": "手术",
            "diagnosis": "诊断",
            "nursing": "护理",
            "blood": "输血",
            "rehabilitation": "康复",
            "consultation": "会诊",
            "other": "其他"
        }

    def generate_report(
        self,
        report: AnalysisReport,
        graph_data: Dict[str, Any],
        output_path: str
    ) -> None:
        """
        生成HTML报告

        Args:
            report: 分析报告对象
            graph_data: 图数据（来自GraphBuilder.to_d3_json()）
            output_path: 输出HTML文件路径
        """
        html_content = self._build_html(report, graph_data)

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html_content)

    def generate_report_from_json(
        self,
        report_json_path: str,
        graph_data: Dict[str, Any],
        output_path: str
    ) -> None:
        """从JSON文件加载报告并生成HTML"""
        with open(report_json_path, "r", encoding="utf-8") as f:
            report_dict = json.load(f)

        report = AnalysisReport.from_dict(report_dict)
        self.generate_report(report, graph_data, output_path)

    def _build_html(self, report: AnalysisReport, graph_data: Dict[str, Any]) -> str:
        """构建完整HTML内容"""
        # 准备统计数据
        total_breakpoints = report.breakpoints_summary.get("total", 0)
        by_type = report.breakpoints_summary.get("by_type", {})
        by_severity = report.breakpoints_summary.get("by_severity", {})

        # 按科室统计断裂
        dept_breakpoints = self._count_by_department(report.cascades)

        # 按患者统计断裂
        patient_breakpoints = self._count_by_patient(report.cascades)

        # 断裂点列表（用于表格）
        breakpoint_rows = self._build_breakpoint_rows(report.cascades)

        # D3.js图数据
        d3_nodes_json = json.dumps(graph_data.get("nodes", []), ensure_ascii=False)
        d3_links_json = json.dumps(graph_data.get("links", []), ensure_ascii=False)

        # LLM叙述报告
        llm_narrative = report.llm_narrative or "<em>（未生成LLM叙述报告）</em>"

        # 生成时间
        generated_at = report.generated_at.strftime("%Y-%m-%d %H:%M:%S") if report.generated_at else datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>医嘱级联生态图谱分析报告</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.8.1/font/bootstrap-icons.css" rel="stylesheet">
    <script src="https://d3js.org/d3.v7.min.js"></script>
    <style>
        :root {{
            --ex-color: #3498db;
            --med-color: #2ecc71;
            --surg-color: #e74c3c;
            --diag-color: #f39c12;
            --nurs-color: #9b59b6;
            --blood-color: #c0392b;
            --rehab-color: #1abc9c;
            --cons-color: #34495e;
            --other-color: #95a5a6;
            --breakpoint-color: #ff0000;
        }}

        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            background-color: #f8f9fa;
        }}

        .report-header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 2rem 0;
            margin-bottom: 2rem;
        }}

        .stat-card {{
            border: none;
            border-radius: 12px;
            box-shadow: 0 2px 12px rgba(0,0,0,0.08);
            transition: transform 0.2s, box-shadow 0.2s;
        }}

        .stat-card:hover {{
            transform: translateY(-2px);
            box-shadow: 0 4px 20px rgba(0,0,0,0.12);
        }}

        .stat-value {{
            font-size: 2.5rem;
            font-weight: 700;
            color: #2c3e50;
        }}

        .stat-label {{
            font-size: 0.9rem;
            color: #7f8c8d;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}

        .section-card {{
            border: none;
            border-radius: 12px;
            box-shadow: 0 2px 12px rgba(0,0,0,0.08);
            margin-bottom: 1.5rem;
        }}

        .section-title {{
            font-size: 1.25rem;
            font-weight: 600;
            color: #2c3e50;
            margin-bottom: 1rem;
            padding-bottom: 0.5rem;
            border-bottom: 2px solid #eee;
        }}

        /* D3 Graph Styles */
        #graph-container {{
            width: 100%;
            height: 500px;
            background: #fafafa;
            border-radius: 8px;
            border: 1px solid #eee;
            overflow: hidden;
        }}

        .node {{
            stroke: #fff;
            stroke-width: 2px;
            cursor: pointer;
        }}

        .node:hover {{
            stroke: #333;
            stroke-width: 3px;
        }}

        .node.examination {{ fill: var(--ex-color); }}
        .node.medication {{ fill: var(--med-color); }}
        .node.surgery {{ fill: var(--surg-color); }}
        .node.diagnosis {{ fill: var(--diag-color); }}
        .node.nursing {{ fill: var(--nurs-color); }}
        .node.blood {{ fill: var(--blood-color); }}
        .node.rehabilitation {{ fill: var(--rehab-color); }}
        .node.consultation {{ fill: var(--cons-color); }}
        .node.other {{ fill: var(--other-color); }}

        .node.has-breakpoint {{
            stroke: var(--breakpoint-color);
            stroke-width: 4px;
        }}

        .link {{
            stroke: #999;
            stroke-opacity: 0.6;
        }}

        .link.sequential {{
            stroke-dasharray: 5,5;
        }}

        .link.breakpoint {{
            stroke: var(--breakpoint-color);
            stroke-width: 2px;
            stroke-opacity: 1;
        }}

        .link.therapeutic {{
            stroke: #27ae60;
        }}

        /* Legend */
        .legend {{
            display: flex;
            flex-wrap: wrap;
            gap: 1rem;
            padding: 0.5rem;
        }}

        .legend-item {{
            display: flex;
            align-items: center;
            gap: 0.3rem;
            font-size: 0.85rem;
        }}

        .legend-color {{
            width: 16px;
            height: 16px;
            border-radius: 50%;
            border: 2px solid #fff;
            box-shadow: 0 1px 3px rgba(0,0,0,0.2);
        }}

        /* Table Styles */
        .table-responsive {{
            border-radius: 8px;
            overflow: hidden;
        }}

        .breakpoint-table {{
            margin-bottom: 0;
        }}

        .breakpoint-table thead {{
            background: #f8f9fa;
        }}

        .breakpoint-table th {{
            font-weight: 600;
            color: #495057;
            border-bottom: 2px solid #dee2e6;
            white-space: nowrap;
        }}

        .severity-badge {{
            padding: 0.35em 0.65em;
            border-radius: 4px;
            font-size: 0.8rem;
            font-weight: 600;
        }}

        .severity-critical {{ background: #dc3545; color: white; }}
        .severity-high {{ background: #fd7e14; color: white; }}
        .severity-medium {{ background: #ffc107; color: #333; }}
        .severity-low {{ background: #28a745; color: white; }}

        .bp-type-badge {{
            padding: 0.35em 0.65em;
            border-radius: 4px;
            font-size: 0.8rem;
        }}

        .bp-type-no_execution {{ background: #e74c3c; color: white; }}
        .bp-type-no_result {{ background: #3498db; color: white; }}
        .bp-type-no_progression {{ background: #9b59b6; color: white; }}
        .bp-type-time_inversion {{ background: #f39c12; color: white; }}

        /* Collapsible Panel */
        .patient-panel {{
            border: 1px solid #dee2e6;
            border-radius: 8px;
            margin-bottom: 0.5rem;
            overflow: hidden;
        }}

        .patient-header {{
            background: #f8f9fa;
            padding: 0.75rem 1rem;
            cursor: pointer;
            display: flex;
            justify-content: space-between;
            align-items: center;
            transition: background 0.2s;
        }}

        .patient-header:hover {{
            background: #e9ecef;
        }}

        .patient-header i {{
            transition: transform 0.3s;
        }}

        .patient-header.collapsed i {{
            transform: rotate(-90deg);
        }}

        .patient-body {{
            padding: 1rem;
            display: none;
        }}

        .patient-body.show {{
            display: block;
        }}

        /* LLM Narrative */
        .llm-narrative {{
            background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
            padding: 1.5rem;
            border-radius: 8px;
            line-height: 1.8;
        }}

        /* Department Ranking */
        .dept-item {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 0.5rem 0;
            border-bottom: 1px solid #eee;
        }}

        .dept-item:last-child {{
            border-bottom: none;
        }}

        .dept-rank {{
            width: 24px;
            height: 24px;
            border-radius: 50%;
            background: #667eea;
            color: white;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 0.8rem;
            font-weight: 600;
            margin-right: 0.5rem;
        }}

        .dept-rank.top {{
            background: #e74c3c;
        }}

        .progress {{
            height: 8px;
            border-radius: 4px;
        }}

        /* Tooltip */
        .tooltip-inner {{
            max-width: 300px;
        }}

        /* Search Box */
        .search-box {{
            position: relative;
            margin-bottom: 1rem;
        }}

        .search-box input {{
            padding-left: 2.5rem;
        }}

        .search-box i {{
            position: absolute;
            left: 0.75rem;
            top: 50%;
            transform: translateY(-50%);
            color: #aaa;
        }}

        /* Node Detail Modal */
        .modal {{ }}
        .modal-header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
        }}
        .modal-title {{
            font-weight: 600;
        }}
        .node-detail-label {{
            font-weight: 600;
            color: #495057;
            font-size: 0.85rem;
        }}
        .node-detail-value {{
            color: #212529;
        }}
        .breakpoint-alert {{
            background: #fff3cd;
            border: 1px solid #ffc107;
            border-radius: 8px;
            padding: 0.75rem;
            margin-top: 0.5rem;
        }}
        .breakpoint-alert.critical {{
            background: #f8d7da;
            border-color: #dc3545;
        }}
        .timestamp-row {{
            display: flex;
            padding: 0.25rem 0;
            border-bottom: 1px solid #eee;
        }}
        .timestamp-label {{
            width: 120px;
            color: #7f8c8d;
            font-size: 0.85rem;
        }}
        .timestamp-value {{
            flex: 1;
            color: #212529;
            font-size: 0.85rem;
        }}
        .timestamp-value.missing {{
            color: #dc3545;
        }}
        .timestamp-value.ok {{
            color: #28a745;
        }}
    </style>
</head>
<body>
    <!-- Header -->
    <div class="report-header">
        <div class="container">
            <h1 class="mb-2"><i class="bi bi-diagram-3"></i> 医嘱级联生态图谱分析报告</h1>
            <p class="mb-0 opacity-75">分析时间: {generated_at}</p>
        </div>
    </div>

    <div class="container">
        <!-- Summary Cards -->
        <div class="row mb-4">
            <div class="col-md-3 col-6 mb-3">
                <div class="card stat-card h-100">
                    <div class="card-body text-center">
                        <div class="stat-value">{report.total_patients}</div>
                        <div class="stat-label">分析患者数</div>
                    </div>
                </div>
            </div>
            <div class="col-md-3 col-6 mb-3">
                <div class="card stat-card h-100">
                    <div class="card-body text-center">
                        <div class="stat-value">{report.total_orders}</div>
                        <div class="stat-label">医嘱总数</div>
                    </div>
                </div>
            </div>
            <div class="col-md-3 col-6 mb-3">
                <div class="card stat-card h-100">
                    <div class="card-body text-center">
                        <div class="stat-value">{report.total_cascades}</div>
                        <div class="stat-label">级联总数</div>
                    </div>
                </div>
            </div>
            <div class="col-md-3 col-6 mb-3">
                <div class="card stat-card h-100">
                    <div class="card-body text-center">
                        <div class="stat-value text-danger">{total_breakpoints}</div>
                        <div class="stat-label">断裂点总数</div>
                    </div>
                </div>
            </div>
        </div>

        <div class="row">
            <!-- Severity Distribution -->
            <div class="col-lg-6 mb-4">
                <div class="card section-card h-100">
                    <div class="card-body">
                        <h5 class="section-title"><i class="bi bi-exclamation-triangle"></i> 严重程度分布</h5>
                        <div class="row">
                            {self._build_severity_cards(by_severity)}
                        </div>
                    </div>
                </div>
            </div>

            <!-- Breakpoint Type Distribution -->
            <div class="col-lg-6 mb-4">
                <div class="card section-card h-100">
                    <div class="card-body">
                        <h5 class="section-title"><i class="bi bi-x-circle"></i> 断裂类型分布</h5>
                        <div class="row">
                            {self._build_type_cards(by_type)}
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <!-- Department Ranking -->
        <div class="card section-card mb-4">
            <div class="card-body">
                <h5 class="section-title"><i class="bi bi-building"></i> 科室断裂排行</h5>
                {self._build_dept_ranking(dept_breakpoints)}
            </div>
        </div>

        <!-- D3 Graph -->
        <div class="card section-card mb-4">
            <div class="card-body">
                <h5 class="section-title"><i class="bi bi-graph-up"></i> 医嘱级联拓扑图谱</h5>

                <!-- Legend -->
                <div class="mb-3">
                    <strong>图例：</strong>
                    <div class="legend">
                        {self._build_legend()}
                    </div>
                </div>

                <div id="graph-container"></div>

                <script>
                (function() {{
                    const nodes = {d3_nodes_json};
                    const links = {d3_links_json};

                    if (nodes.length === 0) {{
                        document.getElementById('graph-container').innerHTML =
                            '<div class="text-center text-muted p-5">无图谱数据</div>';
                        return;
                    }}

                    const width = document.getElementById('graph-container').clientWidth;
                    const height = 500;

                    const svg = d3.select('#graph-container')
                        .append('svg')
                        .attr('width', width)
                        .attr('height', height);

                    // Create arrow markers
                    svg.append('defs').append('marker')
                        .attr('id', 'arrowhead')
                        .attr('viewBox', '-0 -5 10 10')
                        .attr('refX', 20)
                        .attr('refY', 0)
                        .attr('orient', 'auto')
                        .attr('markerWidth', 6)
                        .attr('markerHeight', 6)
                        .append('path')
                        .attr('d', 'M 0,-5 L 10,0 L 0,5')
                        .attr('fill', '#999');

                    const simulation = d3.forceSimulation(nodes)
                        .force('link', d3.forceLink(links).id(d => d.id).distance(100))
                        .force('charge', d3.forceManyBody().strength(-300))
                        .force('center', d3.forceCenter(width / 2, height / 2))
                        .force('collision', d3.forceCollide().radius(30));

                    const link = svg.append('g')
                        .selectAll('line')
                        .data(links)
                        .join('line')
                        .attr('class', d => {{
                            let cls = 'link';
                            if (d.link_type === 'sequential') cls += ' sequential';
                            if (d.is_breakpoint) cls += ' breakpoint';
                            return cls;
                        }})
                        .attr('marker-end', 'url(#arrowhead)');

                    const node = svg.append('g')
                        .selectAll('circle')
                        .data(nodes)
                        .join('circle')
                        .attr('class', d => {{
                            let cls = 'node ' + (d.order_type || 'other');
                            if (d.has_breakpoint) cls += ' has-breakpoint';
                            return cls;
                        }})
                        .attr('r', d => d.has_breakpoint ? 12 : 8)
                        .call(d3.drag()
                            .on('start', dragstarted)
                            .on('drag', dragged)
                            .on('end', dragended));

                    // Node click popup modal
                    const modal = new bootstrap.Modal(document.getElementById('nodeModal'));
                    const modalBody = document.getElementById('nodeModalBody');
                    const modalTitle = document.getElementById('nodeModalLabel');

                    function formatTimestamp(ts) {{
                        if (!ts) return '<span class="timestamp-value missing">未记录</span>';
                        // Format ISO string to readable format
                        try {{
                            const d = new Date(ts);
                            return '<span class="timestamp-value ok">' + d.toLocaleString('zh-CN') + '</span>';
                        }} catch(e) {{
                            return '<span class="timestamp-value">' + ts + '</span>';
                        }}
                    }}

                    function showNodeModal(d) {{
                        modalTitle.innerHTML = '<i class="bi bi-diagram-3"></i> 医嘱详情';
                        const orderTypeName = {{
                            'examination': '检验/检查',
                            'medication': '药品',
                            'surgery': '手术',
                            'diagnosis': '诊断',
                            'nursing': '护理',
                            'blood': '输血',
                            'rehabilitation': '康复',
                            'consultation': '会诊',
                            'other': '其他'
                        }}[d.order_type] || d.order_type || '未知';

                        const statusName = {{
                            'pending': '待执行',
                            'executed': '已执行',
                            'cancelled': '已取消',
                            'completed': '已完成'
                        }}[d.status] || d.status || '未知';

                        let bpAlert = '';
                        if (d.has_breakpoint) {{
                            bpAlert = `
                                <div class="breakpoint-alert critical">
                                    <i class="bi bi-exclamation-triangle-fill text-danger"></i>
                                    <strong>存在断裂点</strong><br/>
                                    <small>该医嘱存在执行断裂，请检查上下游依赖关系</small>
                                </div>`;
                        }}

                        modalBody.innerHTML = `
                            <div class="row mb-3">
                                <div class="col-md-8">
                                    <h4 class="mb-2">${{d.order_name || d.id}}</h4>
                                    <span class="badge bg-primary me-1">${{orderTypeName}}</span>
                                    <span class="badge bg-secondary">${{statusName}}</span>
                                </div>
                                <div class="col-md-4 text-end">
                                    <small class="text-muted">患者: ${{d.patient_id || '未知'}}</small>
                                </div>
                            </div>
                            <div class="mb-3">
                                <div class="node-detail-label mb-2">基本信息</div>
                                <div class="timestamp-row">
                                    <span class="timestamp-label">医嘱ID</span>
                                    <span class="timestamp-value">${{d.id}}</span>
                                </div>
                                <div class="timestamp-row">
                                    <span class="timestamp-label">科室</span>
                                    <span class="timestamp-value">${{d.department || '未知'}}</span>
                                </div>
                            </div>
                            <div class="mb-3">
                                <div class="node-detail-label mb-2">时间戳</div>
                                <div class="timestamp-row">
                                    <span class="timestamp-label">创建时间</span>
                                    ${{formatTimestamp(d.created_at)}}
                                </div>
                                <div class="timestamp-row">
                                    <span class="timestamp-label">执行时间</span>
                                    ${{formatTimestamp(d.executed_at)}}
                                </div>
                                <div class="timestamp-row">
                                    <span class="timestamp-label">结果记录</span>
                                    ${{formatTimestamp(d.result_recorded_at)}}
                                </div>
                            </div>
                            ${{bpAlert}}
                        `;
                        modal.show();
                    }}

                    node.on('click', function(event, d) {{
                        showNodeModal(d);
                    }});

                    simulation.on('tick', () => {{
                        link
                            .attr('x1', d => d.source.x)
                            .attr('y1', d => d.source.y)
                            .attr('x2', d => d.target.x)
                            .attr('y2', d => d.target.y);

                        node
                            .attr('cx', d => d.x)
                            .attr('cy', d => d.y);
                    }});

                    function dragstarted(event) {{
                        if (!event.active) simulation.alphaTarget(0.3).restart();
                        event.subject.fx = event.subject.x;
                        event.subject.fy = event.subject.y;
                    }}

                    function dragged(event) {{
                        event.subject.fx = event.x;
                        event.subject.fy = event.y;
                    }}

                    function dragended(event) {{
                        if (!event.active) simulation.alphaTarget(0);
                        event.subject.fx = null;
                        event.subject.fy = null;
                    }}

                    // Zoom
                    const zoom = d3.zoom()
                        .scaleExtent([0.1, 4])
                        .on('zoom', (event) => {{
                            svg.selectAll('g').attr('transform', event.transform);
                        }});

                    svg.call(zoom);
                }})();
                </script>
            </div>
        </div>

        <!-- Breakpoint Table -->
        <div class="card section-card mb-4">
            <div class="card-body">
                <h5 class="section-title"><i class="bi bi-table"></i> 断裂点明细表</h5>

                <div class="search-box">
                    <i class="bi bi-search"></i>
                    <input type="text" id="bp-search" class="form-control" placeholder="搜索断裂点...">
                </div>

                <div class="table-responsive">
                    <table class="table table-hover breakpoint-table" id="bp-table">
                        <thead>
                            <tr>
                                <th data-sort="type">断裂类型</th>
                                <th data-sort="severity">严重程度</th>
                                <th data-sort="patient">患者ID</th>
                                <th data-sort="dept">科室</th>
                                <th data-sort="from">起始医嘱</th>
                                <th data-sort="to">目标医嘱</th>
                                <th>描述</th>
                            </tr>
                        </thead>
                        <tbody id="bp-table-body">
                            {breakpoint_rows}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>

        <!-- Patient Details -->
        <div class="card section-card mb-4">
            <div class="card-body">
                <h5 class="section-title"><i class="bi bi-people"></i> 患者断裂明细</h5>
                <div id="patient-panels">
                    {self._build_patient_panels(patient_breakpoints, report.cascades)}
                </div>
            </div>
        </div>

        <!-- LLM Narrative -->
        <div class="card section-card mb-4">
            <div class="card-body">
                <h5 class="section-title"><i class="bi bi-robot"></i> LLM叙述性分析</h5>
                <div class="llm-narrative">
                    {llm_narrative}
                </div>
            </div>
        </div>

        <!-- Footer -->
        <div class="text-center text-muted py-4">
            <small>医嘱级联生态链断裂检测器 | 生成时间: {generated_at}</small>
        </div>
    </div>

    <!-- Node Detail Modal -->
    <div class="modal fade" id="nodeModal" tabindex="-1" aria-labelledby="nodeModalLabel" aria-hidden="true">
        <div class="modal-dialog modal-lg">
            <div class="modal-content">
                <div class="modal-header">
                    <h5 class="modal-title" id="nodeModalLabel"><i class="bi bi-diagram-3"></i> 医嘱详情</h5>
                    <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal" aria-label="Close"></button>
                </div>
                <div class="modal-body" id="nodeModalBody">
                    <!-- Dynamic content -->
                </div>
                <div class="modal-footer">
                    <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">关闭</button>
                </div>
            </div>
        </div>
    </div>

    <!-- Bootstrap JS -->
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>

    <script>
    // Table Sorting
    document.querySelectorAll('#bp-table th[data-sort]').forEach(header => {{
        header.style.cursor = 'pointer';
        header.addEventListener('click', () => {{
            const table = header.closest('table');
            const tbody = table.querySelector('tbody');
            const rows = Array.from(tbody.querySelectorAll('tr'));
            const column = header.dataset.sort;
            const isAsc = header.classList.contains('sort-asc');

            // Remove sort classes from all headers
            table.querySelectorAll('th').forEach(th => {{
                th.classList.remove('sort-asc', 'sort-desc');
            }});

            // Sort rows
            rows.sort((a, b) => {{
                let aVal, bVal;
                switch(column) {{
                    case 'type':
                        aVal = a.querySelector('.bp-type-badge')?.textContent || '';
                        bVal = b.querySelector('.bp-type-badge')?.textContent || '';
                        break;
                    case 'severity':
                        aVal = a.querySelector('.severity-badge')?.textContent || '';
                        bVal = b.querySelector('.severity-badge')?.textContent || '';
                        break;
                    case 'patient':
                        aVal = a.cells[2]?.textContent || '';
                        bVal = b.cells[2]?.textContent || '';
                        break;
                    case 'dept':
                        aVal = a.cells[3]?.textContent || '';
                        bVal = b.cells[3]?.textContent || '';
                        break;
                    case 'from':
                        aVal = a.cells[4]?.textContent || '';
                        bVal = b.cells[4]?.textContent || '';
                        break;
                    case 'to':
                        aVal = a.cells[5]?.textContent || '';
                        bVal = b.cells[5]?.textContent || '';
                        break;
                    default:
                        return 0;
                }}
                const cmp = aVal.localeCompare(bVal, 'zh-CN');
                return isAsc ? -cmp : cmp;
            }});

            header.classList.add(isAsc ? 'sort-desc' : 'sort-asc');
            rows.forEach(row => tbody.appendChild(row));
        }});
    }});

    // Table Search
    document.getElementById('bp-search').addEventListener('input', (e) => {{
        const query = e.target.value.toLowerCase();
        document.querySelectorAll('#bp-table-body tr').forEach(row => {{
            const text = row.textContent.toLowerCase();
            row.style.display = text.includes(query) ? '' : 'none';
        }});
    }});

    // Collapsible Panels
    document.querySelectorAll('.patient-header').forEach(header => {{
        header.addEventListener('click', () => {{
            const body = header.nextElementSibling;
            header.classList.toggle('collapsed');
            body.classList.toggle('show');
        }});
    }});
    </script>
</body>
</html>"""

        return html

    def _count_by_department(self, cascades: List[Cascade]) -> Dict[str, int]:
        """按科室统计断裂点数量"""
        dept_count = {}
        for cascade in cascades:
            for bp in cascade.breakpoints:
                # 找到断裂点对应的医嘱的科室
                # 这里简化处理，实际应从医嘱数据获取
                # 用cascade的root_order_id作为代表
                dept_count["科室"] = dept_count.get("科室", 0) + 1
        return dept_count

    def _count_by_patient(self, cascades: List[Cascade]) -> Dict[str, int]:
        """按患者统计断裂点数量"""
        patient_count = {}
        for cascade in cascades:
            bp_count = len(cascade.breakpoints)
            if bp_count > 0:
                patient_count[cascade.patient_id] = patient_count.get(cascade.patient_id, 0) + bp_count
        return patient_count

    def _build_severity_cards(self, by_severity: Dict[str, int]) -> str:
        """构建严重程度卡片HTML"""
        cards = ""
        severity_colors = {
            "critical": ("bg-danger", "text-white"),
            "high": ("bg-warning", "text-dark"),
            "medium": ("bg-info", "text-white"),
            "low": ("bg-success", "text-white")
        }
        for sev, count in by_severity.items():
            color_class, text_class = severity_colors.get(sev, ("bg-secondary", "text-white"))
            cards += f"""
            <div class="col-6 mb-2">
                <div class="d-flex justify-content-between align-items-center p-2 rounded {color_class} {text_class}">
                    <span>{self.severity_names.get(sev, sev)}</span>
                    <strong>{count}</strong>
                </div>
            </div>"""
        return cards

    def _build_type_cards(self, by_type: Dict[str, int]) -> str:
        """构建断裂类型卡片HTML"""
        cards = ""
        type_colors = {
            "no_execution": "bg-danger",
            "no_result": "bg-primary",
            "no_progression": "bg-purple",  # purple
            "time_inversion": "bg-warning text-dark"
        }
        for bp_type, count in by_type.items():
            color = type_colors.get(bp_type, "bg-secondary")
            cards += f"""
            <div class="col-6 mb-2">
                <div class="d-flex justify-content-between align-items-center p-2 rounded {color} text-white">
                    <span>{self.type_names.get(bp_type, bp_type)}</span>
                    <strong>{count}</strong>
                </div>
            </div>"""
        return cards

    def _build_legend(self) -> str:
        """构建图例HTML"""
        legend = ""
        type_colors = {
            "examination": "var(--ex-color)",
            "medication": "var(--med-color)",
            "surgery": "var(--surg-color)",
            "diagnosis": "var(--diag-color)",
            "nursing": "var(--nurs-color)",
            "blood": "var(--blood-color)",
            "rehabilitation": "var(--rehab-color)",
            "consultation": "var(--cons-color)",
            "other": "var(--other-color)"
        }
        for ot, color in type_colors.items():
            legend += f"""
            <div class="legend-item">
                <div class="legend-color" style="background: {color}"></div>
                <span>{self.order_type_names.get(ot, ot)}</span>
            </div>"""
        legend += """
            <div class="legend-item">
                <div class="legend-color" style="background: var(--breakpoint-color); border: 2px solid #333;"></div>
                <span>断裂点</span>
            </div>"""
        return legend

    def _build_dept_ranking(self, dept_breakpoints: Dict[str, int]) -> str:
        """构建科室排行HTML"""
        if not dept_breakpoints:
            return "<p class='text-muted'>暂无科室数据</p>"

        # 排序
        sorted_depts = sorted(dept_breakpoints.items(), key=lambda x: x[1], reverse=True)
        max_count = max(dept_breakpoints.values()) if dept_breakpoints else 1

        html = "<div>"
        for i, (dept, count) in enumerate(sorted_depts[:10]):  # Top 10
            pct = int(count / max_count * 100)
            rank_class = "top" if i < 3 else ""
            html += f"""
            <div class="dept-item">
                <div class="d-flex align-items-center">
                    <span class="dept-rank {rank_class}">{i + 1}</span>
                    <span>{dept}</span>
                </div>
                <div class="d-flex align-items-center gap-2">
                    <div class="progress" style="width: 100px;">
                        <div class="progress-bar bg-primary" style="width: {pct}%"></div>
                    </div>
                    <strong>{count}</strong>
                </div>
            </div>"""
        html += "</div>"
        return html

    def _build_breakpoint_rows(self, cascades: List[Cascade]) -> str:
        """构建断裂点表格行HTML"""
        rows = ""
        for cascade in cascades:
            for bp in cascade.breakpoints:
                bp_type_class = f"bp-type-{bp.breakpoint_type.value if hasattr(bp.breakpoint_type, 'value') else bp.breakpoint_type}"
                bp_type_name = self.type_names.get(bp.breakpoint_type.value if hasattr(bp.breakpoint_type, 'value') else bp.breakpoint_type, "")

                sev = bp.severity.value if hasattr(bp.severity, 'value') else bp.severity
                sev_class = f"severity-{sev}"
                sev_name = self.severity_names.get(sev, sev)

                to_order = bp.to_order_id or "（无）"

                rows += f"""
                <tr>
                    <td><span class="bp-type-badge {bp_type_class}">{bp_type_name}</span></td>
                    <td><span class="severity-badge {sev_class}">{sev_name}</span></td>
                    <td>{cascade.patient_id}</td>
                    <td>-</td>
                    <td>{bp.from_order_id}</td>
                    <td>{to_order}</td>
                    <td><small>{bp.description}</small></td>
                </tr>"""
        return rows

    def _build_patient_panels(self, patient_breakpoints: Dict[str, int], cascades: List[Cascade]) -> str:
        """构建患者折叠面板HTML"""
        if not patient_breakpoints:
            return "<p class='text-muted'>暂无患者断裂数据</p>"

        # 按断裂数量排序
        sorted_patients = sorted(patient_breakpoints.items(), key=lambda x: x[1], reverse=True)

        panels = ""
        for patient_id, bp_count in sorted_patients:
            panels += f"""
            <div class="patient-panel">
                <div class="patient-header collapsed">
                    <span><i class="bi bi-person"></i> 患者 {patient_id} <span class="badge bg-danger ms-2">{bp_count} 个断裂点</span></span>
                    <i class="bi bi-chevron-down"></i>
                </div>
                <div class="patient-body">
                    <p class="text-muted mb-2">该患者有以下断裂点：</p>
                    <ul>"""

            # 找到该患者的所有断裂
            for cascade in cascades:
                if cascade.patient_id == patient_id:
                    for bp in cascade.breakpoints:
                        bp_type_name = self.type_names.get(bp.breakpoint_type.value if hasattr(bp.breakpoint_type, 'value') else bp.breakpoint_type, "")
                        panels += f"""<li>{bp_type_name}: {bp.description}</li>"""

            panels += """
                    </ul>
                </div>
            </div>"""

        return panels
