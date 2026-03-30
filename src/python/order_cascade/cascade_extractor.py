"""
医嘱级联提取器

根据父子关系、时间顺序和医嘱类型依赖规则提取医嘱级联
"""

from typing import List, Dict, Set, Optional
from datetime import datetime, timedelta
from .models import Order, Cascade, CascadeLink, OrderType, OrderStatus


class CascadeExtractor:
    """级联提取器"""

    # 医嘱类型依赖规则：key -> 需要的下一个类型
    DEPENDENCY_RULES = {
        OrderType.EXAMINATION: [OrderType.DIAGNOSIS, OrderType.MEDICATION, OrderType.SURGERY],
        OrderType.MEDICATION: [OrderType.EXAMINATION, OrderType.DIAGNOSIS],
        OrderType.SURGERY: [OrderType.NURSING, OrderType.MEDICATION, OrderType.EXAMINATION],
        OrderType.DIAGNOSIS: [OrderType.MEDICATION, OrderType.SURGERY, OrderType.EXAMINATION],
        OrderType.BLOOD: [OrderType.EXAMINATION, OrderType.MEDICATION],
        OrderType.REHABILITATION: [OrderType.DIAGNOSIS, OrderType.EXAMINATION],
        OrderType.CONSULTATION: [OrderType.DIAGNOSIS, OrderType.MEDICATION],
    }

    # 合理等待时间（小时）
    REASONABLE_WAIT_HOURS = {
        OrderType.EXAMINATION: 24,
        OrderType.MEDICATION: 12,
        OrderType.SURGERY: 48,
        OrderType.BLOOD: 6,
    }

    def __init__(self, max_wait_hours: int = 72):
        self.max_wait_hours = max_wait_hours

    def extract_cascades(self, orders: List[Order]) -> List[Cascade]:
        """
        从医嘱列表中提取级联

        Args:
            orders: 医嘱列表

        Returns:
            级联列表
        """
        # 按患者分组
        patient_orders = self._group_by_patient(orders)

        cascades = []
        cascade_id = 1

        for patient_id, patient_order_list in patient_orders.items():
            # 按时间排序
            sorted_orders = sorted(
                patient_order_list,
                key=lambda x: x.created_at or datetime.min
            )

            # 提取父子关系级联
            parent_cascades = self._extract_parent_cascades(
                patient_id, sorted_orders, cascade_id
            )
            cascades.extend(parent_cascades)
            cascade_id += len(parent_cascades)

            # 提取时序依赖级联
            sequential_cascades = self._extract_sequential_cascades(
                patient_id, sorted_orders, cascade_id
            )
            cascades.extend(sequential_cascades)
            cascade_id += len(sequential_cascades)

        return cascades

    def _group_by_patient(self, orders: List[Order]) -> Dict[str, List[Order]]:
        """按患者分组"""
        patient_orders: Dict[str, List[Order]] = {}
        for order in orders:
            if order.patient_id not in patient_orders:
                patient_orders[order.patient_id] = []
            patient_orders[order.patient_id].append(order)
        return patient_orders

    def _extract_parent_cascades(
        self, patient_id: str, orders: List[Order], start_id: int
    ) -> List[Cascade]:
        """提取基于父子关系的级联"""
        cascades = []

        # 构建 parent_order_id -> [child_orders] 映射
        order_map = {o.id: o for o in orders}
        child_map: Dict[str, List[Order]] = {}

        for order in orders:
            if order.parent_order_id:
                if order.parent_order_id not in child_map:
                    child_map[order.parent_order_id] = []
                child_map[order.parent_order_id].append(order)

        # 找到根医嘱（没有父医嘱的医嘱）
        root_orders = [
            o for o in orders
            if not o.parent_order_id and o.id in child_map
        ]

        for root in root_orders:
            cascade = self._build_cascade_from_root(
                patient_id, root, order_map, child_map, start_id
            )
            cascades.append(cascade)
            start_id += 1

        return cascades

    def _build_cascade_from_root(
        self,
        patient_id: str,
        root: Order,
        order_map: Dict[str, Order],
        child_map: Dict[str, List[Order]],
        cascade_id: int
    ) -> Cascade:
        """从根医嘱构建完整级联"""
        order_ids = [root.id]
        links = []
        queue = [root.id]

        while queue:
            current_id = queue.pop(0)
            children = child_map.get(current_id, [])

            for child in children:
                order_ids.append(child.id)
                links.append(CascadeLink(
                    from_order_id=current_id,
                    to_order_id=child.id,
                    link_type="parent"
                ))
                queue.append(child.id)

        cascade = Cascade(
            id=f"cascade_{cascade_id}",
            patient_id=patient_id,
            root_order_id=root.id,
            order_ids=order_ids,
            links=links,
            depth=len(order_ids)
        )
        return cascade

    def _extract_sequential_cascades(
        self, patient_id: str, orders: List[Order], start_id: int
    ) -> List[Cascade]:
        """提取基于时序依赖的级联"""
        cascades = []
        visited = set()

        for i, current_order in enumerate(orders):
            if current_order.id in visited:
                continue

            # 检查是否有后续医嘱依赖此医嘱
            cascade_orders = [current_order]
            cascade_links = []
            j = i + 1

            while j < len(orders):
                next_order = orders[j]

                # 检查是否存在依赖关系
                if self._has_dependency(current_order, next_order):
                    cascade_orders.append(next_order)
                    cascade_links.append(CascadeLink(
                        from_order_id=current_order.id,
                        to_order_id=next_order.id,
                        link_type="sequential"
                    ))
                    visited.add(next_order.id)
                j += 1

            # 只保留有依赖关系的级联
            if len(cascade_orders) > 1:
                cascade = Cascade(
                    id=f"cascade_{start_id}",
                    patient_id=patient_id,
                    root_order_id=current_order.id,
                    order_ids=[o.id for o in cascade_orders],
                    links=cascade_links,
                    depth=len(cascade_orders)
                )
                cascades.append(cascade)
                start_id += 1

            visited.add(current_order.id)

        return cascades

    def _has_dependency(self, current: Order, next_order: Order) -> bool:
        """判断两个医嘱是否存在依赖关系"""
        if not current.executed_at:
            return False

        if not next_order.created_at:
            return False

        # 时间上：next_order 必须在 current 之后
        if next_order.created_at < current.executed_at:
            return False

        # 检查等待时间是否合理
        wait_hours = (next_order.created_at - current.executed_at).total_seconds() / 3600
        max_wait = self.REASONABLE_WAIT_HOURS.get(current.order_type, self.max_wait_hours)

        if wait_hours > max_wait:
            return False

        # 类型依赖规则
        expected_next_types = self.DEPENDENCY_RULES.get(current.order_type, [])
        return next_order.order_type in expected_next_types

    def get_order_by_id(self, order_id: str, orders: List[Order]) -> Optional[Order]:
        """根据ID获取医嘱"""
        for order in orders:
            if order.id == order_id:
                return order
        return None

    def get_cascade_statistics(self, cascades: List[Cascade]) -> Dict[str, int]:
        """获取级联统计信息"""
        stats = {
            "total_cascades": len(cascades),
            "total_orders": sum(len(c.order_ids) for c in cascades),
            "avg_depth": sum(c.depth for c in cascades) / len(cascades) if cascades else 0,
        }
        return stats
