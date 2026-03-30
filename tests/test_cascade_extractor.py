"""
级联提取器测试
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'python'))

from datetime import datetime, timedelta
from order_cascade.models import Order, Cascade, CascadeLink, OrderType, OrderStatus
from order_cascade.cascade_extractor import CascadeExtractor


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


class TestCascadeExtractorParentChild:
    """父子关系级联提取测试"""

    def test_extract_parent_cascade_basic(self):
        """测试基础父子级联提取"""
        extractor = CascadeExtractor()

        t1 = datetime(2024, 1, 1, 9, 0)
        t2 = datetime(2024, 1, 1, 9, 30)
        t3 = datetime(2024, 1, 1, 10, 0)

        orders = [
            create_order("order_1", "patient_001", OrderType.EXAMINATION, t1, t1),
            create_order("order_2", "patient_001", OrderType.DIAGNOSIS, t2, t2, parent_order_id="order_1"),
            create_order("order_3", "patient_001", OrderType.MEDICATION, t3, t3, parent_order_id="order_2"),
        ]

        cascades = extractor.extract_cascades(orders)

        # 应该提取出至少1个包含order_1的父子级联
        assert len(cascades) >= 1

        # 找到包含order_1的父子级联（可能同时有parent和sequential级联）
        order_1_cascades = [c for c in cascades if "order_1" in c.order_ids]
        assert len(order_1_cascades) >= 1

        # 找父子链路类型的级联
        parent_cascades = [c for c in order_1_cascades if any(l.link_type == "parent" for l in c.links)]
        assert len(parent_cascades) >= 1

        cascade = parent_cascades[0]
        assert cascade.patient_id == "patient_001"
        assert len(cascade.order_ids) == 3
        assert "order_1" in cascade.order_ids
        assert "order_2" in cascade.order_ids
        assert "order_3" in cascade.order_ids

    def test_extract_multiple_parent_cascades(self):
        """测试多个独立父子级联"""
        extractor = CascadeExtractor()

        t1 = datetime(2024, 1, 1, 9, 0)
        t2 = datetime(2024, 1, 1, 9, 30)

        orders = [
            # 第一个级联
            create_order("order_1a", "patient_001", OrderType.EXAMINATION, t1, t1),
            create_order("order_1b", "patient_001", OrderType.DIAGNOSIS, t2, t2, parent_order_id="order_1a"),
            # 第二个级联
            create_order("order_2a", "patient_001", OrderType.EXAMINATION, t1, t1),
            create_order("order_2b", "patient_001", OrderType.DIAGNOSIS, t2, t2, parent_order_id="order_2a"),
        ]

        cascades = extractor.extract_cascades(orders)

        # 应该有2个父子级联
        parent_cascades = [c for c in cascades if len(c.links) > 0 and c.links[0].link_type == "parent"]
        assert len(parent_cascades) == 2


class TestCascadeExtractorSequential:
    """时序依赖级联提取测试"""

    def test_extract_sequential_cascade(self):
        """测试时序依赖级联提取"""
        extractor = CascadeExtractor()

        # 检验 -> 诊断 -> 治疗 时序依赖
        t1 = datetime(2024, 1, 1, 9, 0)
        t2 = datetime(2024, 1, 1, 9, 30)
        t3 = datetime(2024, 1, 1, 10, 0)

        orders = [
            create_order("order_1", "patient_001", OrderType.EXAMINATION, t1, t1, t1 + timedelta(minutes=30)),
            create_order("order_2", "patient_001", OrderType.DIAGNOSIS, t2, t2, t2 + timedelta(minutes=15)),
            create_order("order_3", "patient_001", OrderType.MEDICATION, t3, t3),
        ]

        cascades = extractor.extract_cascades(orders)

        # 应该有级联被提取（父子或时序）
        assert len(cascades) >= 1

    def test_has_dependency(self):
        """测试依赖判断逻辑"""
        extractor = CascadeExtractor()

        # 检验后30分钟，诊断医嘱 - 应该有依赖
        exam_order = create_order(
            "exam_1", "patient_001", OrderType.EXAMINATION,
            datetime(2024, 1, 1, 9, 0),
            datetime(2024, 1, 1, 9, 0),
            datetime(2024, 1, 1, 9, 30)
        )
        diag_order = create_order(
            "diag_1", "patient_001", OrderType.DIAGNOSIS,
            datetime(2024, 1, 1, 9, 35)  # 检验执行后35分钟
        )

        assert extractor._has_dependency(exam_order, diag_order) == True

    def test_has_dependency_no_execution(self):
        """测试依赖判断：未执行的医嘱不产生依赖"""
        extractor = CascadeExtractor()

        # 检验未执行
        exam_order = create_order(
            "exam_1", "patient_001", OrderType.EXAMINATION,
            datetime(2024, 1, 1, 9, 0),
            None  # 未执行
        )
        diag_order = create_order(
            "diag_1", "patient_001", OrderType.DIAGNOSIS,
            datetime(2024, 1, 1, 10, 0)
        )

        assert extractor._has_dependency(exam_order, diag_order) == False

    def test_has_dependency_wait_too_long(self):
        """测试依赖判断：等待时间过长"""
        extractor = CascadeExtractor()

        # 检验执行后，等待超过合理时间（24小时）
        exam_order = create_order(
            "exam_1", "patient_001", OrderType.EXAMINATION,
            datetime(2024, 1, 1, 9, 0),
            datetime(2024, 1, 1, 9, 0),
            datetime(2024, 1, 1, 9, 30)
        )
        diag_order = create_order(
            "diag_1", "patient_001", OrderType.DIAGNOSIS,
            datetime(2024, 1, 3, 9, 0)  # 2天后 - 超过24小时
        )

        assert extractor._has_dependency(exam_order, diag_order) == False


class TestCascadeExtractorGroupByPatient:
    """按患者分组测试"""

    def test_group_by_patient(self):
        """测试按患者分组"""
        extractor = CascadeExtractor()

        orders = [
            create_order("order_1", "patient_001", OrderType.EXAMINATION, datetime(2024, 1, 1, 9, 0)),
            create_order("order_2", "patient_001", OrderType.DIAGNOSIS, datetime(2024, 1, 1, 9, 30)),
            create_order("order_3", "patient_002", OrderType.EXAMINATION, datetime(2024, 1, 1, 9, 0)),
        ]

        grouped = extractor._group_by_patient(orders)

        assert len(grouped) == 2
        assert len(grouped["patient_001"]) == 2
        assert len(grouped["patient_002"]) == 1


class TestCascadeExtractorStatistics:
    """级联统计测试"""

    def test_get_cascade_statistics(self):
        """测试获取级联统计信息"""
        extractor = CascadeExtractor()

        cascades = [
            Cascade(
                id="cascade_1",
                patient_id="patient_001",
                root_order_id="order_1",
                order_ids=["order_1", "order_2", "order_3"],
                depth=3
            ),
            Cascade(
                id="cascade_2",
                patient_id="patient_001",
                root_order_id="order_4",
                order_ids=["order_4", "order_5"],
                depth=2
            ),
        ]

        stats = extractor.get_cascade_statistics(cascades)

        assert stats["total_cascades"] == 2
        assert stats["total_orders"] == 5
        assert stats["avg_depth"] == 2.5
