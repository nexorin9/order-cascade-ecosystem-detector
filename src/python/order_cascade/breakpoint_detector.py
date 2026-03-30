"""
断裂点检测规则引擎

检测4类断裂模式：
- Type1: 开了没做 (executed_at为None且超过合理等待时间)
- Type2: 做了没回 (executed_at存在但result_recorded_at为None)
- Type3: 回了没录 (result_recorded_at存在但未进入下一个依赖医嘱)
- Type4: 时间倒置 (子医嘱时间早于父医嘱)
"""

from typing import List, Dict, Optional
from datetime import datetime, timedelta

from .models import (
    Order, Cascade, CascadeLink, Breakpoint,
    BreakpointType, Severity, OrderType, OrderStatus
)


class BreakpointDetector:
    """断裂点检测器"""

    # 严重程度时间阈值（小时）
    SEVERITY_THRESHOLDS = {
        Severity.CRITICAL: 0,     # 直接导致DRG分组错误
        Severity.HIGH: 12,        # 超过12h未执行
        Severity.MEDIUM: 24,      # 超过24h
        Severity.LOW: 48,         # 超过48h
    }

    # 各医嘱类型的合理等待时间
    REASONABLE_WAIT_HOURS = {
        OrderType.EXAMINATION: 24,
        OrderType.MEDICATION: 12,
        OrderType.SURGERY: 48,
        OrderType.BLOOD: 6,
        OrderType.CONSULTATION: 24,
        OrderType.REHABILITATION: 48,
    }

    def __init__(self):
        pass

    def detect_all_breakpoints(
        self,
        cascades: List[Cascade],
        orders: List[Order]
    ) -> List[Breakpoint]:
        """
        检测所有断裂点

        Args:
            cascades: 级联列表
            orders: 完整医嘱列表

        Returns:
            断裂点列表
        """
        breakpoints = []
        order_map = {o.id: o for o in orders}

        for cascade in cascades:
            # Type1: 开了没做
            bp1 = self.detect_type1_no_execution(cascade, order_map)
            breakpoints.extend(bp1)

            # Type2: 做了没回
            bp2 = self.detect_type2_no_result(cascade, order_map)
            breakpoints.extend(bp2)

            # Type3: 回了没录
            bp3 = self.detect_type3_no_progression(cascade, order_map)
            breakpoints.extend(bp3)

            # Type4: 时间倒置
            bp4 = self.detect_type4_time_inversion(cascade, order_map)
            breakpoints.extend(bp4)

        return breakpoints

    def detect_type1_no_execution(
        self,
        cascade: Cascade,
        order_map: Dict[str, Order]
    ) -> List[Breakpoint]:
        """
        检测Type1断裂：开了没做

        条件：executed_at为None且超过合理等待时间
        """
        breakpoints = []
        now = datetime.now()

        for order_id in cascade.order_ids:
            order = order_map.get(order_id)
            if not order:
                continue

            # 检查是否未执行
            if order.executed_at is None and order.status != OrderStatus.CANCELLED:
                # 检查等待时间
                if order.created_at:
                    wait_hours = (now - order.created_at).total_seconds() / 3600
                    threshold = self.REASONABLE_WAIT_HOURS.get(order.order_type, 24)

                    if wait_hours > threshold:
                        severity = self._calculate_severity(wait_hours)

                        # 判断是否为Critical（直接影响DRG）
                        if self._is_critical_for_drg(order):
                            severity = Severity.CRITICAL

                        breakpoints.append(Breakpoint(
                            cascade_id=cascade.id,
                            from_order_id=order.id,
                            to_order_id=None,
                            breakpoint_type=BreakpointType.NO_EXECUTION,
                            severity=severity,
                            description=f"医嘱「{order.order_name}」开具后{wait_hours:.1f}小时未执行"
                        ))

        return breakpoints

    def detect_type2_no_result(
        self,
        cascade: Cascade,
        order_map: Dict[str, Order]
    ) -> List[Breakpoint]:
        """
        检测Type2断裂：做了没回

        条件：executed_at存在但result_recorded_at为None
        """
        breakpoints = []

        for order_id in cascade.order_ids:
            order = order_map.get(order_id)
            if not order:
                continue

            # 检查是否已执行但无结果
            if order.executed_at is not None and order.result_recorded_at is None:
                # 某些医嘱类型必须有结果记录
                if order.order_type in [OrderType.EXAMINATION, OrderType.BLOOD]:
                    wait_hours = (datetime.now() - order.executed_at).total_seconds() / 3600
                    severity = self._calculate_severity(wait_hours)

                    breakpoints.append(Breakpoint(
                        cascade_id=cascade.id,
                        from_order_id=order.id,
                        to_order_id=None,
                        breakpoint_type=BreakpointType.NO_RESULT,
                        severity=severity,
                        description=f"医嘱「{order.order_name}」已执行但{wait_hours:.1f}小时无结果记录"
                    ))

        return breakpoints

    def detect_type3_no_progression(
        self,
        cascade: Cascade,
        order_map: Dict[str, Order]
    ) -> List[Breakpoint]:
        """
        检测Type3断裂：回了没录

        条件：result_recorded_at存在但未进入下一个依赖医嘱
        """
        breakpoints = []

        for link in cascade.links:
            from_order = order_map.get(link.from_order_id)
            to_order = order_map.get(link.to_order_id)

            if not from_order or not to_order:
                continue

            # 检查from_order是否有结果，但to_order未创建
            if from_order.result_recorded_at and not to_order.created_at:
                wait_hours = (datetime.now() - from_order.result_recorded_at).total_seconds() / 3600

                if wait_hours > self.REASONABLE_WAIT_HOURS.get(from_order.order_type, 24):
                    severity = self._calculate_severity(wait_hours)

                    breakpoints.append(Breakpoint(
                        cascade_id=cascade.id,
                        from_order_id=from_order.id,
                        to_order_id=to_order.id,
                        breakpoint_type=BreakpointType.NO_PROGRESSION,
                        severity=severity,
                        description=f"医嘱「{from_order.order_name}」已有结果，但后续医嘱「{to_order.order_name}」未开具"
                    ))

        return breakpoints

    def detect_type4_time_inversion(
        self,
        cascade: Cascade,
        order_map: Dict[str, Order]
    ) -> List[Breakpoint]:
        """
        检测Type4断裂：时间倒置

        条件：子医嘱时间早于父医嘱
        """
        breakpoints = []

        for link in cascade.links:
            from_order = order_map.get(link.from_order_id)
            to_order = order_map.get(link.to_order_id)

            if not from_order or not to_order:
                continue

            # 检查时间倒置
            if link.link_type == "parent":
                # 父子关系：子医嘱应该在父医嘱之后
                if from_order.created_at and to_order.created_at:
                    if to_order.created_at < from_order.created_at:
                        breakpoints.append(Breakpoint(
                            cascade_id=cascade.id,
                            from_order_id=from_order.id,
                            to_order_id=to_order.id,
                            breakpoint_type=BreakpointType.TIME_INVERSION,
                            severity=Severity.CRITICAL,  # 时间倒置是严重问题
                            description=f"时间倒置：子医嘱「{to_order.order_name}」创建时间早于父医嘱「{from_order.order_name}」"
                        ))

                # 检查执行时间倒置
                if from_order.executed_at and to_order.executed_at:
                    if to_order.executed_at < from_order.executed_at:
                        breakpoints.append(Breakpoint(
                            cascade_id=cascade.id,
                            from_order_id=from_order.id,
                            to_order_id=to_order.id,
                            breakpoint_type=BreakpointType.TIME_INVERSION,
                            severity=Severity.CRITICAL,
                            description=f"执行时间倒置：子医嘱「{to_order.order_name}」执行时间早于父医嘱「{from_order.order_name}」"
                        ))

        return breakpoints

    def _calculate_severity(self, wait_hours: float) -> Severity:
        """根据等待时间计算严重程度"""
        if wait_hours >= self.SEVERITY_THRESHOLDS[Severity.CRITICAL]:
            return Severity.CRITICAL
        elif wait_hours >= self.SEVERITY_THRESHOLDS[Severity.HIGH]:
            return Severity.HIGH
        elif wait_hours >= self.SEVERITY_THRESHOLDS[Severity.MEDIUM]:
            return Severity.MEDIUM
        else:
            return Severity.LOW

    def _is_critical_for_drg(self, order: Order) -> bool:
        """判断是否直接影响DRG分组"""
        # 关键医嘱类型：手术、有创操作、主要检查
        critical_types = [OrderType.SURGERY, OrderType.BLOOD]
        return order.order_type in critical_types

    def get_breakpoints_summary(
        self,
        breakpoints: List[Breakpoint]
    ) -> Dict[str, int]:
        """获取断裂点统计摘要"""
        summary = {
            "total": len(breakpoints),
            "by_type": {},
            "by_severity": {},
        }

        for bp in breakpoints:
            # 按类型统计
            bp_type = bp.breakpoint_type.value if hasattr(bp.breakpoint_type, 'value') else str(bp.breakpoint_type)
            summary["by_type"][bp_type] = summary["by_type"].get(bp_type, 0) + 1

            # 按严重程度统计
            severity = bp.severity.value if hasattr(bp.severity, 'value') else str(bp.severity)
            summary["by_severity"][severity] = summary["by_severity"].get(severity, 0) + 1

        return summary

    def breakpoint_to_dict(self, breakpoint: Breakpoint) -> Dict:
        """断裂点转字典（JSON序列化）"""
        return breakpoint.to_dict()
