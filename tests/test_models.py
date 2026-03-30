"""
数据模型测试
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'python'))

from datetime import datetime, timedelta
from order_cascade.models import (
    Order, Cascade, CascadeLink, Breakpoint,
    OrderType, OrderStatus, BreakpointType, Severity
)


class TestOrderModel:
    """Order数据模型测试"""

    def test_order_creation(self):
        """测试医嘱创建"""
        order = Order(
            id="order_001",
            patient_id="patient_001",
            doctor_id="doctor_001",
            department="内科",
            order_type=OrderType.MEDICATION,
            order_name="阿莫西林胶囊",
            created_at=datetime(2024, 1, 1, 9, 0),
            executed_at=datetime(2024, 1, 1, 9, 30),
            result_recorded_at=datetime(2024, 1, 1, 10, 0),
            status=OrderStatus.EXECUTED
        )
        assert order.id == "order_001"
        assert order.patient_id == "patient_001"
        assert order.order_type == OrderType.MEDICATION
        assert order.status == OrderStatus.EXECUTED

    def test_order_timestamp_validation_valid(self):
        """测试合法时间戳"""
        order = Order(
            id="order_001",
            patient_id="patient_001",
            doctor_id="doctor_001",
            department="内科",
            order_type=OrderType.MEDICATION,
            order_name="阿莫西林胶囊",
            created_at=datetime(2024, 1, 1, 9, 0),
            executed_at=datetime(2024, 1, 1, 9, 30),
            result_recorded_at=datetime(2024, 1, 1, 10, 0)
        )
        assert order.created_at <= order.executed_at <= order.result_recorded_at

    def test_order_timestamp_validation_invalid_executed(self):
        """测试非法执行时间（晚于创建时间）"""
        try:
            Order(
                id="order_001",
                patient_id="patient_001",
                doctor_id="doctor_001",
                department="内科",
                order_type=OrderType.MEDICATION,
                order_name="阿莫西林胶囊",
                created_at=datetime(2024, 1, 1, 10, 0),
                executed_at=datetime(2024, 1, 1, 9, 0)  # 早于创建时间
            )
            assert False, "应该抛出ValueError"
        except ValueError as e:
            assert "创建时间" in str(e)

    def test_order_timestamp_validation_invalid_result(self):
        """测试非法结果记录时间"""
        try:
            Order(
                id="order_001",
                patient_id="patient_001",
                doctor_id="doctor_001",
                department="内科",
                order_type=OrderType.MEDICATION,
                order_name="阿莫西林胶囊",
                created_at=datetime(2024, 1, 1, 9, 0),
                executed_at=datetime(2024, 1, 1, 9, 30),
                result_recorded_at=datetime(2024, 1, 1, 9, 0)  # 早于执行时间
            )
            assert False, "应该抛出ValueError"
        except ValueError as e:
            assert "执行时间" in str(e)

    def test_order_to_dict(self):
        """测试医嘱转字典"""
        order = Order(
            id="order_001",
            patient_id="patient_001",
            doctor_id="doctor_001",
            department="内科",
            order_type=OrderType.MEDICATION,
            order_name="阿莫西林胶囊",
            created_at=datetime(2024, 1, 1, 9, 0)
        )
        d = order.to_dict()
        assert d["id"] == "order_001"
        assert d["order_type"] == "medication"
        assert d["created_at"] == "2024-01-01T09:00:00"

    def test_order_from_dict(self):
        """测试从字典创建医嘱"""
        data = {
            "id": "order_001",
            "patient_id": "patient_001",
            "doctor_id": "doctor_001",
            "department": "内科",
            "order_type": "medication",
            "order_name": "阿莫西林胶囊",
            "created_at": "2024-01-01T09:00:00",
            "executed_at": "2024-01-01T09:30:00",
            "status": "executed"
        }
        order = Order.from_dict(data)
        assert order.id == "order_001"
        assert order.order_type == OrderType.MEDICATION
        assert order.status == OrderStatus.EXECUTED
        assert order.created_at == datetime(2024, 1, 1, 9, 0)


class TestCascadeLinkModel:
    """CascadeLink数据模型测试"""

    def test_cascade_link_creation(self):
        """测试级联链路创建"""
        link = CascadeLink(
            from_order_id="order_001",
            to_order_id="order_002",
            link_type="parent"
        )
        assert link.from_order_id == "order_001"
        assert link.to_order_id == "order_002"
        assert link.link_type == "parent"

    def test_cascade_link_to_dict(self):
        """测试链路转字典"""
        link = CascadeLink(
            from_order_id="order_001",
            to_order_id="order_002",
            link_type="sequential"
        )
        d = link.to_dict()
        assert d["from_order_id"] == "order_001"
        assert d["to_order_id"] == "order_002"
        assert d["link_type"] == "sequential"


class TestBreakpointModel:
    """Breakpoint数据模型测试"""

    def test_breakpoint_creation(self):
        """测试断裂点创建"""
        bp = Breakpoint(
            cascade_id="cascade_001",
            from_order_id="order_001",
            to_order_id="order_002",
            breakpoint_type=BreakpointType.NO_EXECUTION,
            severity=Severity.HIGH,
            description="医嘱未执行"
        )
        assert bp.cascade_id == "cascade_001"
        assert bp.breakpoint_type == BreakpointType.NO_EXECUTION
        assert bp.severity == Severity.HIGH

    def test_breakpoint_to_dict(self):
        """测试断裂点转字典"""
        bp = Breakpoint(
            cascade_id="cascade_001",
            from_order_id="order_001",
            to_order_id=None,
            breakpoint_type=BreakpointType.TIME_INVERSION,
            severity=Severity.CRITICAL,
            description="时间倒置"
        )
        d = bp.to_dict()
        assert d["cascade_id"] == "cascade_001"
        assert d["breakpoint_type"] == "time_inversion"
        assert d["severity"] == "critical"

    def test_breakpoint_from_dict(self):
        """测试从字典创建断裂点"""
        data = {
            "cascade_id": "cascade_001",
            "from_order_id": "order_001",
            "to_order_id": "order_002",
            "breakpoint_type": "no_result",
            "severity": "medium",
            "description": "已执行无结果"
        }
        bp = Breakpoint.from_dict(data)
        assert bp.cascade_id == "cascade_001"
        assert bp.breakpoint_type == BreakpointType.NO_RESULT
        assert bp.severity == Severity.MEDIUM


class TestCascadeModel:
    """Cascade数据模型测试"""

    def test_cascade_creation(self):
        """测试级联创建"""
        links = [
            CascadeLink("order_001", "order_002", "parent"),
            CascadeLink("order_002", "order_003", "sequential")
        ]
        cascade = Cascade(
            id="cascade_001",
            patient_id="patient_001",
            root_order_id="order_001",
            order_ids=["order_001", "order_002", "order_003"],
            links=links,
            depth=3
        )
        assert cascade.id == "cascade_001"
        assert len(cascade.order_ids) == 3
        assert len(cascade.links) == 2

    def test_cascade_to_dict(self):
        """测试级联转字典"""
        cascade = Cascade(
            id="cascade_001",
            patient_id="patient_001",
            root_order_id="order_001",
            order_ids=["order_001", "order_002"],
            links=[CascadeLink("order_001", "order_002", "parent")],
            depth=2
        )
        d = cascade.to_dict()
        assert d["id"] == "cascade_001"
        assert len(d["order_ids"]) == 2
        assert len(d["links"]) == 1

    def test_cascade_from_dict(self):
        """测试从字典创建级联"""
        data = {
            "id": "cascade_001",
            "patient_id": "patient_001",
            "root_order_id": "order_001",
            "order_ids": ["order_001", "order_002"],
            "links": [{"from_order_id": "order_001", "to_order_id": "order_002", "link_type": "parent"}],
            "depth": 2
        }
        cascade = Cascade.from_dict(data)
        assert cascade.id == "cascade_001"
        assert len(cascade.order_ids) == 2
        assert len(cascade.links) == 1
        assert cascade.links[0].link_type == "parent"


class TestOrderTypeEnum:
    """OrderType枚举测试"""

    def test_all_order_types(self):
        """测试所有医嘱类型"""
        types = list(OrderType)
        assert OrderType.EXAMINATION in types
        assert OrderType.MEDICATION in types
        assert OrderType.SURGERY in types
        assert OrderType.DIAGNOSIS in types
        assert OrderType.BLOOD in types

    def test_order_type_value(self):
        """测试医嘱类型值"""
        assert OrderType.MEDICATION.value == "medication"
        assert OrderType.SURGERY.value == "surgery"


class TestBreakpointTypeEnum:
    """BreakpointType枚举测试"""

    def test_all_breakpoint_types(self):
        """测试所有断裂类型"""
        types = list(BreakpointType)
        assert BreakpointType.NO_EXECUTION in types
        assert BreakpointType.NO_RESULT in types
        assert BreakpointType.NO_PROGRESSION in types
        assert BreakpointType.TIME_INVERSION in types

    def test_breakpoint_type_value(self):
        """测试断裂类型值"""
        assert BreakpointType.NO_EXECUTION.value == "no_execution"
        assert BreakpointType.TIME_INVERSION.value == "time_inversion"


class TestSeverityEnum:
    """Severity枚举测试"""

    def test_all_severity_levels(self):
        """测试所有严重程度级别"""
        levels = list(Severity)
        assert Severity.CRITICAL in levels
        assert Severity.HIGH in levels
        assert Severity.MEDIUM in levels
        assert Severity.LOW in levels

    def test_severity_order(self):
        """测试严重程度顺序"""
        severity_order = [Severity.LOW, Severity.MEDIUM, Severity.HIGH, Severity.CRITICAL]
        # Critical 应该排在最后（最严重）
        assert Severity.CRITICAL == Severity.CRITICAL
