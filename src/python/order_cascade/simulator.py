"""
模拟数据生成器

生成模拟HIS医嘱数据用于测试
"""

import json
import random
from datetime import datetime, timedelta
from typing import List, Dict, Any
from .models import Order, OrderType, OrderStatus


class Simulator:
    """模拟数据生成器"""

    DEPARTMENTS = [
        "呼吸内科", "消化内科", "心内科", "神经内科", "肾内科",
        "普外科", "骨科", "神经外科", "泌尿外科", "心外科",
        "妇产科", "儿科", "眼科", "耳鼻喉科", "ICU", "急诊科"
    ]

    DOCTORS = [
        f"DR{i:03d}" for i in range(1, 51)
    ]

    def __init__(self, seed: int = 42):
        random.seed(seed)

    def generate_sample_data(self, num_patients: int = 50) -> List[Order]:
        """
        生成示例医嘱数据

        Args:
            num_patients: 患者数量

        Returns:
            医嘱列表
        """
        orders = []
        patient_id = 1
        order_id = 1

        for _ in range(num_patients):
            # 为每个患者生成多个级联（2-4个）
            num_cascades = random.randint(2, 4)

            for _ in range(num_cascades):
                cascade_type = random.choice([
                    "antibiotic",      # 抗生素级联
                    "surgery",         # 手术级联
                    "examination"      # 检查级联
                ])

                if cascade_type == "antibiotic":
                    cascade_orders = self._generate_antibiotic_cascade(
                        patient_id, order_id
                    )
                elif cascade_type == "surgery":
                    cascade_orders = self._generate_surgery_cascade(
                        patient_id, order_id
                    )
                else:
                    cascade_orders = self._generate_examination_cascade(
                        patient_id, order_id
                    )

                orders.extend(cascade_orders)
                order_id += len(cascade_orders)

            patient_id += 1

        return orders

    def _generate_antibiotic_cascade(
        self,
        patient_id: int,
        start_order_id: int
    ) -> List[Order]:
        """生成抗生素级联：培养 -> 药敏 -> 调整用药 -> 确认"""
        base_time = datetime.now() - timedelta(days=random.randint(1, 7))
        department = random.choice(self.DEPARTMENTS)
        doctor_id = random.choice(self.DOCTORS)
        patient_str = f"P{patient_id:04d}"

        orders = []

        # 1. 细菌培养
        order1 = Order(
            id=f"O{start_order_id:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.EXAMINATION,
            order_name="细菌培养+药敏试验",
            created_at=base_time,
            executed_at=base_time + timedelta(hours=2),
            result_recorded_at=base_time + timedelta(hours=48),
            status=OrderStatus.COMPLETED
        )
        orders.append(order1)

        # 2. 根据培养结果调整用药（有时断裂）
        order2 = Order(
            id=f"O{start_order_id + 1:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.MEDICATION,
            order_name="抗生素调整",
            parent_order_id=order1.id,
            created_at=base_time + timedelta(hours=50),
            executed_at=base_time + timedelta(hours=52) if random.random() > 0.2 else None,  # 20%概率断了
            result_recorded_at=base_time + timedelta(hours=54) if random.random() > 0.2 else None,
            status=OrderStatus.EXECUTED if random.random() > 0.2 else OrderStatus.CREATED
        )
        orders.append(order2)

        # 3. 复查炎症指标
        order3 = Order(
            id=f"O{start_order_id + 2:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.EXAMINATION,
            order_name="CRP/PCT复查",
            parent_order_id=order2.id if random.random() > 0.3 else None,
            created_at=base_time + timedelta(days=2),
            executed_at=base_time + timedelta(days=2, hours=1),
            result_recorded_at=base_time + timedelta(days=2, hours=3) if random.random() > 0.15 else None,
            status=OrderStatus.EXECUTED
        )
        orders.append(order3)

        # 4. 确认治疗方案
        order4 = Order(
            id=f"O{start_order_id + 3:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.DIAGNOSIS,
            order_name="治疗方案确认",
            parent_order_id=order3.id if random.random() > 0.2 else None,
            created_at=base_time + timedelta(days=3),
            status=OrderStatus.CREATED
        )
        orders.append(order4)

        return orders

    def _generate_surgery_cascade(
        self,
        patient_id: int,
        start_order_id: int
    ) -> List[Order]:
        """生成手术级联：术前检查 -> 手术 -> 麻醉 -> 术后镇痛 -> 并发症监测"""
        base_time = datetime.now() - timedelta(days=random.randint(1, 5))
        department = random.choice(["普外科", "骨科", "神经外科"])
        doctor_id = random.choice(self.DOCTORS)
        patient_str = f"P{patient_id:04d}"

        orders = []

        # 1. 术前检查
        order1 = Order(
            id=f"O{start_order_id:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.EXAMINATION,
            order_name="术前常规检查",
            created_at=base_time,
            executed_at=base_time + timedelta(hours=3),
            result_recorded_at=base_time + timedelta(hours=6),
            status=OrderStatus.COMPLETED
        )
        orders.append(order1)

        # 2. 手术安排
        order2 = Order(
            id=f"O{start_order_id + 1:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.SURGERY,
            order_name="外科手术",
            parent_order_id=order1.id,
            created_at=base_time + timedelta(hours=8),
            executed_at=base_time + timedelta(days=1),
            status=OrderStatus.EXECUTED
        )
        orders.append(order2)

        # 3. 麻醉
        order3 = Order(
            id=f"O{start_order_id + 2:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department="麻醉科",
            order_type=OrderType.SURGERY,
            order_name="全身麻醉",
            parent_order_id=order2.id,
            created_at=base_time + timedelta(days=1),
            executed_at=base_time + timedelta(days=1),
            status=OrderStatus.EXECUTED
        )
        orders.append(order3)

        # 4. 术后镇痛（有时断裂）
        order4 = Order(
            id=f"O{start_order_id + 3:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.MEDICATION,
            order_name="术后镇痛泵",
            parent_order_id=order3.id,
            created_at=base_time + timedelta(days=1, hours=2),
            executed_at=base_time + timedelta(days=1, hours=3) if random.random() > 0.25 else None,
            result_recorded_at=base_time + timedelta(days=1, hours=4) if random.random() > 0.25 else None,
            status=OrderStatus.EXECUTED if random.random() > 0.25 else OrderStatus.CREATED
        )
        orders.append(order4)

        # 5. 术后并发症监测
        order5 = Order(
            id=f"O{start_order_id + 4:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.NURSING,
            order_name="术后生命体征监测",
            parent_order_id=order4.id,
            created_at=base_time + timedelta(days=1, hours=6),
            executed_at=base_time + timedelta(days=1, hours=7) if random.random() > 0.1 else None,
            status=OrderStatus.EXECUTED if random.random() > 0.1 else OrderStatus.CREATED
        )
        orders.append(order5)

        return orders

    def _generate_examination_cascade(
        self,
        patient_id: int,
        start_order_id: int
    ) -> List[Order]:
        """生成检查级联：检查 -> 结果 -> 诊断 -> 治疗"""
        base_time = datetime.now() - timedelta(days=random.randint(1, 3))
        department = random.choice(self.DEPARTMENTS)
        doctor_id = random.choice(self.DOCTORS)
        patient_str = f"P{patient_id:04d}"

        orders = []

        # 1. 影像检查
        order1 = Order(
            id=f"O{start_order_id:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.EXAMINATION,
            order_name="CT/MRI检查",
            created_at=base_time,
            executed_at=base_time + timedelta(hours=4),
            result_recorded_at=base_time + timedelta(hours=24),
            status=OrderStatus.COMPLETED
        )
        orders.append(order1)

        # 2. 诊断
        order2 = Order(
            id=f"O{start_order_id + 1:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.DIAGNOSIS,
            order_name="影像诊断报告",
            parent_order_id=order1.id,
            created_at=base_time + timedelta(hours=26),
            executed_at=base_time + timedelta(hours=26),
            status=OrderStatus.EXECUTED
        )
        orders.append(order2)

        # 3. 治疗方案
        order3 = Order(
            id=f"O{start_order_id + 2:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.MEDICATION,
            order_name="药物治疗",
            parent_order_id=order2.id,
            created_at=base_time + timedelta(days=1),
            executed_at=base_time + timedelta(days=1, hours=1) if random.random() > 0.3 else None,
            status=OrderStatus.EXECUTED if random.random() > 0.3 else OrderStatus.CREATED
        )
        orders.append(order3)

        return orders

    def save_to_json(self, orders: List[Order], filepath: str) -> None:
        """保存到JSON文件"""
        data = [order.to_dict() for order in orders]
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    @staticmethod
    def load_from_json(filepath: str) -> List[Order]:
        """从JSON文件加载"""
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        return [Order.from_dict(item) for item in data]

    def validate_data_integrity(self, orders: List[Order]) -> Dict[str, Any]:
        """
        验证医嘱数据的完整性和一致性

        Returns:
            包含验证结果的字典：
            - is_valid: bool, 数据是否通过验证
            - type1_no_execution: int, 开了没做数量
            - type2_no_result: int, 做了没回数量
            - type3_no_progression: int, 回了没录数量
            - type4_time_inversion: int, 时间倒置数量
            - errors: List[str], 错误列表
            - department_consistency: Dict[str, int], 科室一致性统计
        """
        from collections import defaultdict
        from datetime import datetime

        type1_no_exec = 0  # 开了没做: executed_at is None
        type2_no_result = 0  # 做了没回: executed_at exists but result_recorded_at is None
        type3_no_prog = 0  # 回了没录: result_recorded_at exists but no child order
        type4_time_inv = 0  # 时间倒置: child created_at < parent created_at
        errors = []
        department_counts = defaultdict(int)

        # 按患者分组
        by_patient = defaultdict(list)
        for o in orders:
            by_patient[o.patient_id].append(o)
            department_counts[o.department] += 1

        # 检查每个患者的医嘱链
        for o in orders:
            # Type 1: 开了没做
            if o.executed_at is None and o.created_at is not None:
                type1_no_exec += 1

            # Type 2: 做了没回
            elif o.executed_at is not None and o.result_recorded_at is None:
                type2_no_result += 1

            # Type 4: 时间倒置（子医嘱创建时间早于父医嘱创建时间）- 这是注入的断裂，不算数据错误
            if o.parent_order_id:
                parent = next((x for x in orders if x.id == o.parent_order_id), None)
                if parent and o.created_at and parent.created_at:
                    if o.created_at < parent.created_at:
                        type4_time_inv += 1
                        # 时间倒置是注入的断裂类型，不加入 errors 列表

            # Type 3: 回了没录（该医嘱已有结果记录但没有子医嘱延续）
            if o.result_recorded_at is not None:
                has_child = any(x.parent_order_id == o.id for x in orders)
                if not has_child:
                    type3_no_prog += 1

        # 验证时间戳逻辑（利用 Order 模型的校验）
        # 注意：Order.validate_timestamps() 只校验 created_at <= executed_at <= result_recorded_at
        # 不校验 parent-child 时间关系（那是 Type 4 断裂，属于正常检测范围）
        for o in orders:
            try:
                o.validate_timestamps()
            except ValueError as e:
                errors.append(f"时间戳错误 [{o.id}]: {str(e)}")

        # 数据有效性：只有时间戳逻辑错误（created_at > executed_at 等）才视为无效
        # 时间倒置（Type 4）是注入的断裂类型，不影响数据有效性
        is_valid = len([e for e in errors if "时间戳错误" in e]) == 0

        return {
            "is_valid": is_valid,
            "type1_no_execution": type1_no_exec,
            "type2_no_result": type2_no_result,
            "type3_no_progression": type3_no_prog,
            "type4_time_inversion": type4_time_inv,
            "errors": errors,
            "department_consistency": dict(department_counts),
            "total_orders": len(orders),
            "total_patients": len(by_patient),
        }

    def generate_with_explicit_breakpoints(
        self,
        num_patients: int = 50,
        break_ratios: Dict[str, float] = None
    ) -> List[Order]:
        """
        生成带有显式断裂注入的医嘱数据

        Args:
            num_patients: 患者数量
            break_ratios: 各类型断裂的注入比例，默认为:
                - type1_no_execution: 0.15 (开了没做)
                - type2_no_result: 0.20 (做了没回)
                - type3_no_progression: 0.10 (回了没录)
                - type4_time_inversion: 0.08 (时间倒置)

        Returns:
            医嘱列表
        """
        if break_ratios is None:
            break_ratios = {
                "type1_no_execution": 0.15,
                "type2_no_result": 0.20,
                "type3_no_progression": 0.10,
                "type4_time_inversion": 0.08,
            }

        orders = []
        patient_id = 1
        order_id = 1

        for _ in range(num_patients):
            num_cascades = random.randint(2, 4)

            for _ in range(num_cascades):
                cascade_type = random.choice(["antibiotic", "surgery", "examination"])

                if cascade_type == "antibiotic":
                    cascade_orders = self._generate_antibiotic_cascade_explicit(
                        patient_id, order_id, break_ratios
                    )
                elif cascade_type == "surgery":
                    cascade_orders = self._generate_surgery_cascade_explicit(
                        patient_id, order_id, break_ratios
                    )
                else:
                    cascade_orders = self._generate_examination_cascade_explicit(
                        patient_id, order_id, break_ratios
                    )

                orders.extend(cascade_orders)
                order_id += len(cascade_orders)

            patient_id += 1

        return orders

    def _generate_antibiotic_cascade_explicit(
        self,
        patient_id: int,
        start_order_id: int,
        break_ratios: Dict[str, float]
    ) -> List[Order]:
        """显式注入断裂的抗生素级联"""
        base_time = datetime.now() - timedelta(days=random.randint(1, 7))
        department = random.choice(self.DEPARTMENTS)
        doctor_id = random.choice(self.DOCTORS)
        patient_str = f"P{patient_id:04d}"

        orders = []

        # 1. 细菌培养（完整）
        order1 = Order(
            id=f"O{start_order_id:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.EXAMINATION,
            order_name="细菌培养+药敏试验",
            created_at=base_time,
            executed_at=base_time + timedelta(hours=2),
            result_recorded_at=base_time + timedelta(hours=48),
            status=OrderStatus.COMPLETED
        )
        orders.append(order1)

        # 2. 抗生素调整（可能Type1或Type2断裂）
        should_break_type1 = random.random() < break_ratios["type1_no_execution"]
        should_break_type2 = random.random() < break_ratios["type2_no_result"]

        order2 = Order(
            id=f"O{start_order_id + 1:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.MEDICATION,
            order_name="抗生素调整",
            parent_order_id=order1.id,
            created_at=base_time + timedelta(hours=50),
            executed_at=None if should_break_type1 else base_time + timedelta(hours=52),
            result_recorded_at=None if (should_break_type1 or should_break_type2) else base_time + timedelta(hours=54),
            status=OrderStatus.CREATED if should_break_type1 else OrderStatus.EXECUTED
        )
        orders.append(order2)

        # 3. 复查炎症指标（可能Type2或Type3断裂）
        has_parent = random.random() > 0.3
        should_break_type2b = random.random() < break_ratios["type2_no_result"]
        should_break_type3 = random.random() < break_ratios["type3_no_progression"]

        order3 = Order(
            id=f"O{start_order_id + 2:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.EXAMINATION,
            order_name="CRP/PCT复查",
            parent_order_id=order2.id if has_parent else None,
            created_at=base_time + timedelta(days=2),
            executed_at=base_time + timedelta(days=2, hours=1),
            result_recorded_at=None if should_break_type2b else (base_time + timedelta(days=2, hours=3) if not should_break_type3 else None),
            status=OrderStatus.EXECUTED
        )
        orders.append(order3)

        # 4. 治疗方案确认（可能Type1或Type4断裂）
        should_break_type1b = random.random() < break_ratios["type1_no_execution"]
        should_break_type4 = random.random() < break_ratios["type4_time_inversion"]

        confirm_time = base_time + timedelta(days=3)
        if should_break_type4:
            confirm_time = base_time + timedelta(hours=40)  # 早于order3创建时间

        order4 = Order(
            id=f"O{start_order_id + 3:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.DIAGNOSIS,
            order_name="治疗方案确认",
            parent_order_id=order3.id if random.random() > 0.2 else None,
            created_at=confirm_time,
            executed_at=None if should_break_type1b else confirm_time + timedelta(hours=1),
            result_recorded_at=None if should_break_type1b else confirm_time + timedelta(hours=2),
            status=OrderStatus.CREATED if should_break_type1b else OrderStatus.EXECUTED
        )
        orders.append(order4)

        return orders

    def _generate_surgery_cascade_explicit(
        self,
        patient_id: int,
        start_order_id: int,
        break_ratios: Dict[str, float]
    ) -> List[Order]:
        """显式注入断裂的手术级联"""
        base_time = datetime.now() - timedelta(days=random.randint(1, 5))
        department = random.choice(["普外科", "骨科", "神经外科"])
        doctor_id = random.choice(self.DOCTORS)
        patient_str = f"P{patient_id:04d}"

        orders = []

        # 1. 术前检查（完整）
        order1 = Order(
            id=f"O{start_order_id:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.EXAMINATION,
            order_name="术前常规检查",
            created_at=base_time,
            executed_at=base_time + timedelta(hours=3),
            result_recorded_at=base_time + timedelta(hours=6),
            status=OrderStatus.COMPLETED
        )
        orders.append(order1)

        # 2. 手术安排（完整）
        order2 = Order(
            id=f"O{start_order_id + 1:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.SURGERY,
            order_name="外科手术",
            parent_order_id=order1.id,
            created_at=base_time + timedelta(hours=8),
            executed_at=base_time + timedelta(days=1),
            status=OrderStatus.EXECUTED
        )
        orders.append(order2)

        # 3. 麻醉（完整）
        order3 = Order(
            id=f"O{start_order_id + 2:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department="麻醉科",
            order_type=OrderType.SURGERY,
            order_name="全身麻醉",
            parent_order_id=order2.id,
            created_at=base_time + timedelta(days=1),
            executed_at=base_time + timedelta(days=1),
            status=OrderStatus.EXECUTED
        )
        orders.append(order3)

        # 4. 术后镇痛（可能Type1断裂）
        should_break_type1 = random.random() < break_ratios["type1_no_execution"]
        order4 = Order(
            id=f"O{start_order_id + 3:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.MEDICATION,
            order_name="术后镇痛泵",
            parent_order_id=order3.id,
            created_at=base_time + timedelta(days=1, hours=2),
            executed_at=None if should_break_type1 else base_time + timedelta(days=1, hours=3),
            result_recorded_at=None if should_break_type1 else base_time + timedelta(days=1, hours=4),
            status=OrderStatus.CREATED if should_break_type1 else OrderStatus.EXECUTED
        )
        orders.append(order4)

        # 5. 术后并发症监测（可能Type1或Type3断裂）
        should_break_type1b = random.random() < break_ratios["type1_no_execution"]
        should_break_type3 = random.random() < break_ratios["type3_no_progression"]
        order5 = Order(
            id=f"O{start_order_id + 4:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.NURSING,
            order_name="术后生命体征监测",
            parent_order_id=order4.id,
            created_at=base_time + timedelta(days=1, hours=6),
            executed_at=None if should_break_type1b else base_time + timedelta(days=1, hours=7),
            result_recorded_at=None if (should_break_type1b or should_break_type3) else base_time + timedelta(days=2),
            status=OrderStatus.CREATED if should_break_type1b else OrderStatus.EXECUTED
        )
        orders.append(order5)

        return orders

    def _generate_examination_cascade_explicit(
        self,
        patient_id: int,
        start_order_id: int,
        break_ratios: Dict[str, float]
    ) -> List[Order]:
        """显式注入断裂的检查级联"""
        base_time = datetime.now() - timedelta(days=random.randint(1, 3))
        department = random.choice(self.DEPARTMENTS)
        doctor_id = random.choice(self.DOCTORS)
        patient_str = f"P{patient_id:04d}"

        orders = []

        # 1. 影像检查（完整）
        order1 = Order(
            id=f"O{start_order_id:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.EXAMINATION,
            order_name="CT/MRI检查",
            created_at=base_time,
            executed_at=base_time + timedelta(hours=4),
            result_recorded_at=base_time + timedelta(hours=24),
            status=OrderStatus.COMPLETED
        )
        orders.append(order1)

        # 2. 诊断（可能Type4断裂）
        should_break_type4 = random.random() < break_ratios["type4_time_inversion"]
        diag_time = base_time + timedelta(hours=26)
        if should_break_type4:
            diag_time = base_time - timedelta(hours=2)  # 早于检查创建

        order2 = Order(
            id=f"O{start_order_id + 1:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.DIAGNOSIS,
            order_name="影像诊断报告",
            parent_order_id=order1.id,
            created_at=diag_time,
            executed_at=diag_time,
            status=OrderStatus.EXECUTED
        )
        orders.append(order2)

        # 3. 治疗方案（可能Type1或Type2断裂）
        should_break_type1 = random.random() < break_ratios["type1_no_execution"]
        should_break_type2 = random.random() < break_ratios["type2_no_result"]
        order3 = Order(
            id=f"O{start_order_id + 2:05d}",
            patient_id=patient_str,
            doctor_id=doctor_id,
            department=department,
            order_type=OrderType.MEDICATION,
            order_name="药物治疗",
            parent_order_id=order2.id,
            created_at=base_time + timedelta(days=1),
            executed_at=None if should_break_type1 else base_time + timedelta(days=1, hours=1),
            result_recorded_at=None if (should_break_type1 or should_break_type2) else base_time + timedelta(days=1, hours=3),
            status=OrderStatus.CREATED if should_break_type1 else OrderStatus.EXECUTED
        )
        orders.append(order3)

        return orders
