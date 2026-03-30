"""
图构建器测试
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'python'))

from datetime import datetime, timedelta
from order_cascade.models import Order, Cascade, CascadeLink, OrderType, OrderStatus
from order_cascade.graph_builder import GraphBuilder


def create_order(
    order_id: str,
    patient_id: str,
    order_type: OrderType,
    created_at: datetime,
    executed_at: datetime = None,
    result_recorded_at: datetime = None,
    parent_order_id: str = None,
    status: OrderStatus = OrderStatus.CREATED
) -> Order:
    """测试辅助：创建医嘱"""
    return Order(
        id=order_id,
        patient_id=patient_id,
        doctor_id="doctor_001",
        department="内科",
        order_type=order_type,
        order_name=f"{order_type.value}_{order_id}",
        parent_order_id=parent_order_id,
        created_at=created_at,
        executed_at=executed_at,
        result_recorded_at=result_recorded_at,
        status=status
    )


class TestGraphBuilderBasic:
    """图构建器基础测试"""

    def test_add_order_node(self):
        """测试添加医嘱节点"""
        builder = GraphBuilder()

        order = create_order(
            "order_001", "patient_001", OrderType.MEDICATION,
            datetime(2024, 1, 1, 9, 0),
            datetime(2024, 1, 1, 9, 30)
        )

        builder.add_order_node(order)

        assert builder.graph.number_of_nodes() == 1
        assert "order_001" in builder.graph.nodes()

        node_data = builder.graph.nodes["order_001"]
        assert node_data["order_type"] == "medication"
        assert node_data["patient_id"] == "patient_001"
        assert node_data["order_name"] == "medication_order_001"

    def test_add_dependency_edge(self):
        """测试添加依赖边"""
        builder = GraphBuilder()

        order1 = create_order("order_001", "patient_001", OrderType.EXAMINATION, datetime(2024, 1, 1, 9, 0))
        order2 = create_order("order_002", "patient_001", OrderType.DIAGNOSIS, datetime(2024, 1, 1, 9, 30))

        builder.add_order_node(order1)
        builder.add_order_node(order2)

        link = CascadeLink("order_001", "order_002", "parent")
        builder.add_dependency_edge(link)

        assert builder.graph.number_of_edges() == 1
        assert builder.graph.has_edge("order_001", "order_002")

        edge_data = builder.graph.get_edge_data("order_001", "order_002")
        assert edge_data["link_type"] == "parent"


class TestGraphBuilderBuildGraph:
    """构建完整图测试"""

    def test_build_graph(self):
        """测试从级联构建图"""
        builder = GraphBuilder()

        orders = [
            create_order("order_001", "patient_001", OrderType.EXAMINATION, datetime(2024, 1, 1, 9, 0)),
            create_order("order_002", "patient_001", OrderType.DIAGNOSIS, datetime(2024, 1, 1, 9, 30)),
            create_order("order_003", "patient_001", OrderType.MEDICATION, datetime(2024, 1, 1, 10, 0)),
        ]

        cascades = [
            Cascade(
                id="cascade_001",
                patient_id="patient_001",
                root_order_id="order_001",
                order_ids=["order_001", "order_002", "order_003"],
                links=[
                    CascadeLink("order_001", "order_002", "parent"),
                    CascadeLink("order_002", "order_003", "sequential"),
                ]
            )
        ]

        builder.build_graph(cascades, orders)

        assert builder.graph.number_of_nodes() == 3
        assert builder.graph.number_of_edges() == 2


class TestGraphBuilderValidate:
    """DAG验证测试"""

    def test_validate_dag_valid(self):
        """测试有效DAG"""
        builder = GraphBuilder()

        orders = [
            create_order("order_001", "patient_001", OrderType.EXAMINATION, datetime(2024, 1, 1, 9, 0)),
            create_order("order_002", "patient_001", OrderType.DIAGNOSIS, datetime(2024, 1, 1, 9, 30)),
        ]

        cascades = [
            Cascade(
                id="cascade_001",
                patient_id="patient_001",
                root_order_id="order_001",
                order_ids=["order_001", "order_002"],
                links=[CascadeLink("order_001", "order_002", "parent")]
            )
        ]

        builder.build_graph(cascades, orders)
        is_valid, errors = builder.validate_dag()

        assert is_valid == True
        assert len(errors) == 0


class TestGraphBuilderMetrics:
    """节点度量测试"""

    def test_compute_node_metrics(self):
        """测试计算节点度量"""
        builder = GraphBuilder()

        orders = [
            create_order("order_001", "patient_001", OrderType.EXAMINATION, datetime(2024, 1, 1, 9, 0)),
            create_order("order_002", "patient_001", OrderType.DIAGNOSIS, datetime(2024, 1, 1, 9, 30)),
            create_order("order_003", "patient_001", OrderType.MEDICATION, datetime(2024, 1, 1, 10, 0)),
        ]

        cascades = [
            Cascade(
                id="cascade_001",
                patient_id="patient_001",
                root_order_id="order_001",
                order_ids=["order_001", "order_002", "order_003"],
                links=[
                    CascadeLink("order_001", "order_002", "parent"),
                    CascadeLink("order_002", "order_003", "parent"),
                ]
            )
        ]

        builder.build_graph(cascades, orders)
        metrics = builder.compute_node_metrics()

        assert "order_001" in metrics
        assert "order_002" in metrics
        assert "order_003" in metrics

        # order_001 是根节点
        assert metrics["order_001"]["is_root"] == True
        assert metrics["order_001"]["in_degree"] == 0

        # order_003 是叶子节点
        assert metrics["order_003"]["is_leaf"] == True
        assert metrics["order_003"]["out_degree"] == 0

    def test_compute_node_depth(self):
        """测试计算节点深度"""
        builder = GraphBuilder()

        orders = [
            create_order("order_001", "patient_001", OrderType.EXAMINATION, datetime(2024, 1, 1, 9, 0)),
            create_order("order_002", "patient_001", OrderType.DIAGNOSIS, datetime(2024, 1, 1, 9, 30)),
            create_order("order_003", "patient_001", OrderType.MEDICATION, datetime(2024, 1, 1, 10, 0)),
        ]

        cascades = [
            Cascade(
                id="cascade_001",
                patient_id="patient_001",
                root_order_id="order_001",
                order_ids=["order_001", "order_002", "order_003"],
                links=[
                    CascadeLink("order_001", "order_002", "parent"),
                    CascadeLink("order_002", "order_003", "parent"),
                ]
            )
        ]

        builder.build_graph(cascades, orders)

        depth_001 = builder.compute_node_depth("order_001")
        depth_002 = builder.compute_node_depth("order_002")
        depth_003 = builder.compute_node_depth("order_003")

        assert depth_001 == 0
        assert depth_002 == 1
        assert depth_003 == 2


class TestGraphBuilderTopologySummary:
    """拓扑统计测试"""

    def test_get_topology_summary(self):
        """测试获取拓扑统计"""
        builder = GraphBuilder()

        orders = [
            create_order("order_001", "patient_001", OrderType.EXAMINATION, datetime(2024, 1, 1, 9, 0)),
            create_order("order_002", "patient_001", OrderType.DIAGNOSIS, datetime(2024, 1, 1, 9, 30)),
            create_order("order_003", "patient_001", OrderType.MEDICATION, datetime(2024, 1, 1, 10, 0)),
        ]

        cascades = [
            Cascade(
                id="cascade_001",
                patient_id="patient_001",
                root_order_id="order_001",
                order_ids=["order_001", "order_002", "order_003"],
                links=[
                    CascadeLink("order_001", "order_002", "parent"),
                    CascadeLink("order_002", "order_003", "parent"),
                ]
            )
        ]

        builder.build_graph(cascades, orders)
        summary = builder.get_topology_summary()

        assert summary["num_nodes"] == 3
        assert summary["num_edges"] == 2
        assert summary["is_dag"] == True
        assert "depth_distribution" in summary


class TestGraphBuilderAdjacency:
    """邻接表测试"""

    def test_to_adjacency_list(self):
        """测试输出邻接表"""
        builder = GraphBuilder()

        orders = [
            create_order("order_001", "patient_001", OrderType.EXAMINATION, datetime(2024, 1, 1, 9, 0)),
            create_order("order_002", "patient_001", OrderType.DIAGNOSIS, datetime(2024, 1, 1, 9, 30)),
        ]

        cascades = [
            Cascade(
                id="cascade_001",
                patient_id="patient_001",
                root_order_id="order_001",
                order_ids=["order_001", "order_002"],
                links=[CascadeLink("order_001", "order_002", "parent")]
            )
        ]

        builder.build_graph(cascades, orders)
        adjacency = builder.to_adjacency_list()

        assert "order_001" in adjacency
        assert len(adjacency["order_001"]["neighbors"]) == 1
        assert adjacency["order_001"]["neighbors"][0]["node_id"] == "order_002"


class TestGraphBuilderD3Json:
    """D3.js JSON输出测试"""

    def test_to_d3_json(self):
        """测试输出D3.js格式"""
        builder = GraphBuilder()

        orders = [
            create_order("order_001", "patient_001", OrderType.EXAMINATION, datetime(2024, 1, 1, 9, 0)),
            create_order("order_002", "patient_001", OrderType.DIAGNOSIS, datetime(2024, 1, 1, 9, 30)),
        ]

        cascades = [
            Cascade(
                id="cascade_001",
                patient_id="patient_001",
                root_order_id="order_001",
                order_ids=["order_001", "order_002"],
                links=[CascadeLink("order_001", "order_002", "parent")]
            )
        ]

        builder.build_graph(cascades, orders)
        d3_data = builder.to_d3_json()

        assert "nodes" in d3_data
        assert "links" in d3_data
        assert len(d3_data["nodes"]) == 2
        assert len(d3_data["links"]) == 1

        # 验证节点包含必要字段
        node = d3_data["nodes"][0]
        assert "id" in node
        assert "order_type" in node
        assert "patient_id" in node
        assert "created_at" in node

        # 验证边包含必要字段
        link = d3_data["links"][0]
        assert "source" in link
        assert "target" in link
        assert "link_type" in link


class TestGraphBuilderBreakpointMarking:
    """断裂点标记测试"""

    def test_mark_breakpoint_node(self):
        """测试标记断裂节点"""
        builder = GraphBuilder()

        order = create_order("order_001", "patient_001", OrderType.MEDICATION, datetime(2024, 1, 1, 9, 0))
        builder.add_order_node(order)

        builder.mark_breakpoint("order_001")

        assert builder.graph.nodes["order_001"]["has_breakpoint"] == True

    def test_mark_breakpoint_edge(self):
        """测试标记断裂边"""
        builder = GraphBuilder()

        order1 = create_order("order_001", "patient_001", OrderType.EXAMINATION, datetime(2024, 1, 1, 9, 0))
        order2 = create_order("order_002", "patient_001", OrderType.DIAGNOSIS, datetime(2024, 1, 1, 9, 30))

        builder.add_order_node(order1)
        builder.add_order_node(order2)
        builder.add_dependency_edge(CascadeLink("order_001", "order_002", "parent"))

        builder.mark_breakpoint("order_001", "order_002")

        assert builder.graph["order_001"]["order_002"]["is_breakpoint"] == True
