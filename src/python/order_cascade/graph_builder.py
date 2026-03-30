"""
DAG拓扑图构建器

使用networkx构建级联依赖拓扑图
"""

import networkx as nx
from typing import List, Dict, Any, Tuple, Optional
from .models import Order, Cascade, CascadeLink


class GraphBuilder:
    """图构建器"""

    def __init__(self):
        self.graph = nx.DiGraph()

    def build_graph(self, cascades: List[Cascade], orders: List[Order]) -> nx.DiGraph:
        """
        从级联列表构建DAG

        Args:
            cascades: 级联列表
            orders: 完整医嘱列表（用于补充节点信息）

        Returns:
            networkx有向图
        """
        self.graph = nx.DiGraph()

        # 创建医嘱ID到医嘱对象的映射
        order_map = {o.id: o for o in orders}

        # 添加所有医嘱作为节点
        for order in orders:
            self.add_order_node(order)

        # 添加级联依赖边
        for cascade in cascades:
            for link in cascade.links:
                self.add_dependency_edge(link)

        return self.graph

    def add_order_node(self, order: Order) -> None:
        """添加医嘱节点"""
        self.graph.add_node(
            order.id,
            order_type=order.order_type.value if hasattr(order.order_type, 'value') else str(order.order_type),
            status=order.status.value if hasattr(order.status, 'value') else str(order.status),
            order_name=order.order_name,
            department=order.department,
            patient_id=order.patient_id,
            created_at=order.created_at.isoformat() if order.created_at else None,
            executed_at=order.executed_at.isoformat() if order.executed_at else None,
            result_recorded_at=order.result_recorded_at.isoformat() if order.result_recorded_at else None,
            has_breakpoint=False,
        )

    def add_dependency_edge(self, link: CascadeLink) -> None:
        """添加依赖边"""
        self.graph.add_edge(
            link.from_order_id,
            link.to_order_id,
            link_type=link.link_type
        )

    def mark_breakpoint(self, from_order_id: str, to_order_id: Optional[str] = None) -> None:
        """标记断裂点"""
        if from_order_id in self.graph.nodes:
            self.graph.nodes[from_order_id]['has_breakpoint'] = True

        if to_order_id and self.graph.has_edge(from_order_id, to_order_id):
            self.graph[from_order_id][to_order_id]['is_breakpoint'] = True

    def validate_dag(self) -> Tuple[bool, List[str]]:
        """
        验证是否为有效DAG（检测环）

        Returns:
            (is_valid, error_messages)
        """
        errors = []

        if not nx.is_directed_acyclic_graph(self.graph):
            cycles = list(nx.simple_cycles(self.graph))
            errors.append(f"检测到环: {cycles}")
            return False, errors

        return True, errors

    def compute_node_metrics(self) -> Dict[str, Any]:
        """计算节点度量"""
        metrics = {}

        for node_id in self.graph.nodes():
            predecessors = list(self.graph.predecessors(node_id))
            successors = list(self.graph.successors(node_id))

            # 计算层级深度（从根节点到该节点的最长路径）
            depth = self.compute_node_depth(node_id)

            metrics[node_id] = {
                "in_degree": self.graph.in_degree(node_id),
                "out_degree": self.graph.out_degree(node_id),
                "num_predecessors": len(predecessors),
                "num_successors": len(successors),
                "depth": depth,
                "is_leaf": self.graph.out_degree(node_id) == 0,
                "is_root": self.graph.in_degree(node_id) == 0,
            }

        return metrics

    def get_topology_summary(self) -> Dict[str, Any]:
        """获取拓扑图统计摘要"""
        # 识别孤立节点
        isolated = list(nx.isolates(self.graph))

        # 计算强连通分量
        try:
            sccs = list(nx.strongly_connected_components(self.graph))
            num_sccs = len(sccs)
            largest_scc_size = max(len(scc) for scc in sccs) if sccs else 0
        except nx.NetworkXError:
            num_sccs = 0
            largest_scc_size = 0

        # 计算节点层级分布
        depth_distribution: Dict[int, int] = {}
        for node_id in self.graph.nodes():
            try:
                depth = self.compute_node_depth(node_id)
                depth_distribution[depth] = depth_distribution.get(depth, 0) + 1
            except nx.NetworkXError:
                pass

        summary = {
            "num_nodes": self.graph.number_of_nodes(),
            "num_edges": self.graph.number_of_edges(),
            "num_isolated_nodes": len(isolated),
            "isolated_nodes": isolated,
            "num_strongly_connected_components": num_sccs,
            "largest_scc_size": largest_scc_size,
            "depth_distribution": depth_distribution,
            "is_dag": nx.is_directed_acyclic_graph(self.graph),
        }

        return summary

    def compute_node_depth(self, node_id: str) -> int:
        """计算节点深度（从根节点的最长路径）"""
        if node_id not in self.graph:
            raise nx.NetworkXError(f"Node {node_id} not in graph")

        # 找到所有根节点（入度为0的节点）
        roots = [n for n in self.graph.nodes() if self.graph.in_degree(n) == 0]

        if not roots:
            return 0

        # 计算从每个根节点到该节点的最长路径
        max_depth = 0
        for root in roots:
            try:
                path_length = nx.shortest_path_length(self.graph, root, node_id)
                max_depth = max(max_depth, path_length)
            except (nx.NetworkXError, nx.NetworkXNoPath):
                # 不存在路径
                pass

        return max_depth

    def to_adjacency_list(self) -> Dict[str, List[Dict[str, Any]]]:
        """输出邻接表（用于可视化）"""
        adjacency = {}

        for node_id in self.graph.nodes():
            neighbors = []
            for successor in self.graph.successors(node_id):
                edge_data = self.graph.get_edge_data(node_id, successor)
                neighbors.append({
                    "node_id": successor,
                    "link_type": edge_data.get("link_type", "unknown"),
                    "is_breakpoint": edge_data.get("is_breakpoint", False)
                })

            node_data = self.graph.nodes[node_id]
            adjacency[node_id] = {
                "node_id": node_id,
                "order_type": node_data.get("order_type"),
                "order_name": node_data.get("order_name"),
                "status": node_data.get("status"),
                "has_breakpoint": node_data.get("has_breakpoint", False),
                "neighbors": neighbors
            }

        return adjacency

    def to_d3_json(self) -> Dict[str, Any]:
        """输出D3.js力导向图所需的JSON格式"""
        nodes = []
        links = []

        # 添加节点
        for node_id in self.graph.nodes():
            node_data = self.graph.nodes[node_id]
            nodes.append({
                "id": node_id,
                "order_type": node_data.get("order_type"),
                "order_name": node_data.get("order_name"),
                "status": node_data.get("status"),
                "has_breakpoint": node_data.get("has_breakpoint", False),
                "department": node_data.get("department"),
                "patient_id": node_data.get("patient_id"),
                "created_at": node_data.get("created_at"),
                "executed_at": node_data.get("executed_at"),
                "result_recorded_at": node_data.get("result_recorded_at"),
            })

        # 添加边
        for from_id, to_id in self.graph.edges():
            edge_data = self.graph.get_edge_data(from_id, to_id)
            links.append({
                "source": from_id,
                "target": to_id,
                "link_type": edge_data.get("link_type", "unknown"),
                "is_breakpoint": edge_data.get("is_breakpoint", False)
            })

        return {
            "nodes": nodes,
            "links": links
        }
