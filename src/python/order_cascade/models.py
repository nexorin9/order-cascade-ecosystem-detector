"""
数据模型定义
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any
import json


class OrderType(Enum):
    """医嘱类型枚举"""
    EXAMINATION = "examination"       # 检验/检查
    MEDICATION = "medication"         # 药品
    SURGERY = "surgery"               # 手术
    DIAGNOSIS = "diagnosis"           # 诊断
    NURSING = "nursing"               # 护理
    BLOOD = "blood"                   # 输血
    REHABILITATION = "rehabilitation"  # 康复
    CONSULTATION = "consultation"      # 会诊
    OTHER = "other"                   # 其他


class BreakpointType(Enum):
    """断裂类型枚举"""
    NO_EXECUTION = "no_execution"       # 开了没做
    NO_RESULT = "no_result"              # 做了没回
    NO_PROGRESSION = "no_progression"   # 回了没录
    TIME_INVERSION = "time_inversion"   # 时间倒置


class Severity(Enum):
    """严重程度枚举"""
    CRITICAL = "critical"  # 直接导致DRG分组错误
    HIGH = "high"          # 超过12h未执行
    MEDIUM = "medium"      # 超过24h
    LOW = "low"            # 超过48h


class OrderStatus(Enum):
    """医嘱状态"""
    CREATED = "created"       # 已创建
    EXECUTED = "executed"     # 已执行
    COMPLETED = "completed"   # 已完成
    CANCELLED = "cancelled"   # 已取消


@dataclass
class Order:
    """医嘱数据模型"""
    id: str
    patient_id: str
    doctor_id: str
    department: str
    order_type: OrderType
    order_name: str
    parent_order_id: Optional[str] = None
    created_at: Optional[datetime] = None
    executed_at: Optional[datetime] = None
    result_recorded_at: Optional[datetime] = None
    status: OrderStatus = OrderStatus.CREATED

    def validate_timestamps(self) -> None:
        """验证时间戳逻辑：created_at <= executed_at <= result_recorded_at"""
        if self.created_at is None:
            return

        if self.executed_at is not None:
            if self.created_at > self.executed_at:
                raise ValueError(
                    f"医嘱 {self.id} 时间戳逻辑错误：创建时间 ({self.created_at}) "
                    f"晚于执行时间 ({self.executed_at})"
                )

        if self.result_recorded_at is not None:
            if self.executed_at is not None and self.executed_at > self.result_recorded_at:
                raise ValueError(
                    f"医嘱 {self.id} 时间戳逻辑错误：执行时间 ({self.executed_at}) "
                    f"晚于结果记录时间 ({self.result_recorded_at})"
                )
            if self.created_at > self.result_recorded_at:
                raise ValueError(
                    f"医嘱 {self.id} 时间戳逻辑错误：创建时间 ({self.created_at}) "
                    f"晚于结果记录时间 ({self.result_recorded_at})"
                )

    def __post_init__(self) -> None:
        """数据类初始化后验证"""
        self.validate_timestamps()

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（JSON序列化）"""
        return {
            "id": self.id,
            "patient_id": self.patient_id,
            "doctor_id": self.doctor_id,
            "department": self.department,
            "order_type": self.order_type.value if isinstance(self.order_type, OrderType) else self.order_type,
            "order_name": self.order_name,
            "parent_order_id": self.parent_order_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "executed_at": self.executed_at.isoformat() if self.executed_at else None,
            "result_recorded_at": self.result_recorded_at.isoformat() if self.result_recorded_at else None,
            "status": self.status.value if isinstance(self.status, OrderStatus) else self.status,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Order":
        """从字典创建（JSON反序列化）"""
        created_at = None
        if data.get("created_at"):
            created_at = datetime.fromisoformat(data["created_at"])

        executed_at = None
        if data.get("executed_at"):
            executed_at = datetime.fromisoformat(data["executed_at"])

        result_recorded_at = None
        if data.get("result_recorded_at"):
            result_recorded_at = datetime.fromisoformat(data["result_recorded_at"])

        order_type = data.get("order_type", "other")
        if isinstance(order_type, str):
            order_type = OrderType(order_type)

        status = data.get("status", "created")
        if isinstance(status, str):
            status = OrderStatus(status)

        instance = cls(
            id=data["id"],
            patient_id=data["patient_id"],
            doctor_id=data["doctor_id"],
            department=data["department"],
            order_type=order_type,
            order_name=data["order_name"],
            parent_order_id=data.get("parent_order_id"),
            created_at=created_at,
            executed_at=executed_at,
            result_recorded_at=result_recorded_at,
            status=status,
        )
        instance.validate_timestamps()
        return instance


@dataclass
class CascadeLink:
    """级联链路"""
    from_order_id: str
    to_order_id: str
    link_type: str  # 'parent' | 'sequential' | 'therapeutic'

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CascadeLink":
        return cls(**data)


@dataclass
class Breakpoint:
    """断裂点"""
    cascade_id: str
    from_order_id: str
    to_order_id: Optional[str]
    breakpoint_type: BreakpointType
    severity: Severity
    description: str
    detected_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "cascade_id": self.cascade_id,
            "from_order_id": self.from_order_id,
            "to_order_id": self.to_order_id,
            "breakpoint_type": self.breakpoint_type.value if isinstance(self.breakpoint_type, BreakpointType) else self.breakpoint_type,
            "severity": self.severity.value if isinstance(self.severity, Severity) else self.severity,
            "description": self.description,
            "detected_at": self.detected_at.isoformat() if self.detected_at else None,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Breakpoint":
        bp_type = data.get("breakpoint_type", "no_execution")
        if isinstance(bp_type, str):
            bp_type = BreakpointType(bp_type)

        severity = data.get("severity", "medium")
        if isinstance(severity, str):
            severity = Severity(severity)

        detected_at = None
        if data.get("detected_at"):
            detected_at = datetime.fromisoformat(data["detected_at"])

        return cls(
            cascade_id=data["cascade_id"],
            from_order_id=data["from_order_id"],
            to_order_id=data.get("to_order_id"),
            breakpoint_type=bp_type,
            severity=severity,
            description=data["description"],
            detected_at=detected_at,
        )


@dataclass
class Cascade:
    """完整级联"""
    id: str
    patient_id: str
    root_order_id: str
    order_ids: List[str] = field(default_factory=list)
    links: List[CascadeLink] = field(default_factory=list)
    breakpoints: List[Breakpoint] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    depth: int = 0  # 级联深度

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "patient_id": self.patient_id,
            "root_order_id": self.root_order_id,
            "order_ids": self.order_ids,
            "links": [link.to_dict() if isinstance(link, CascadeLink) else link for link in self.links],
            "breakpoints": [bp.to_dict() if isinstance(bp, Breakpoint) else bp for bp in self.breakpoints],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "depth": self.depth,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Cascade":
        links = [CascadeLink.from_dict(l) if isinstance(l, dict) else l for l in data.get("links", [])]
        breakpoints = [Breakpoint.from_dict(b) if isinstance(b, dict) else b for b in data.get("breakpoints", [])]

        created_at = None
        if data.get("created_at"):
            created_at = datetime.fromisoformat(data["created_at"])

        return cls(
            id=data["id"],
            patient_id=data["patient_id"],
            root_order_id=data["root_order_id"],
            order_ids=data.get("order_ids", []),
            links=links,
            breakpoints=breakpoints,
            created_at=created_at or datetime.now(),
            depth=data.get("depth", 0),
        )


@dataclass
class AnalysisReport:
    """分析报告"""
    total_patients: int
    total_orders: int
    total_cascades: int
    cascades_by_type: Dict[str, int] = field(default_factory=dict)
    breakpoints_summary: Dict[str, int] = field(default_factory=dict)
    severity_summary: Dict[str, int] = field(default_factory=dict)
    cascades: List[Cascade] = field(default_factory=list)
    llm_narrative: Optional[str] = None
    generated_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_patients": self.total_patients,
            "total_orders": self.total_orders,
            "total_cascades": self.total_cascades,
            "cascades_by_type": self.cascades_by_type,
            "breakpoints_summary": self.breakpoints_summary,
            "severity_summary": self.severity_summary,
            "cascades": [c.to_dict() if isinstance(c, Cascade) else c for c in self.cascades],
            "llm_narrative": self.llm_narrative,
            "generated_at": self.generated_at.isoformat() if self.generated_at else None,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AnalysisReport":
        cascades = [Cascade.from_dict(c) if isinstance(c, dict) else c for c in data.get("cascades", [])]

        generated_at = None
        if data.get("generated_at"):
            generated_at = datetime.fromisoformat(data["generated_at"])

        return cls(
            total_patients=data.get("total_patients", 0),
            total_orders=data.get("total_orders", 0),
            total_cascades=data.get("total_cascades", 0),
            cascades_by_type=data.get("cascades_by_type", {}),
            breakpoints_summary=data.get("breakpoints_summary", {}),
            severity_summary=data.get("severity_summary", {}),
            cascades=cascades,
            llm_narrative=data.get("llm_narrative"),
            generated_at=generated_at or datetime.now(),
        )