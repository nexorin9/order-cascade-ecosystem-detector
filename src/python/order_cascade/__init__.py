"""
医嘱级联生态链断裂检测器 (Order Cascade Ecosystem Detector)

构建HIS医嘱之间的依赖拓扑图，检测级联断裂（开了没做、做了没回、回了没录），
生成医嘱生态图谱和LLM叙述性分析报告。
"""

__version__ = "0.1.0"

from .models import Order, Cascade, CascadeLink, Breakpoint, OrderType, Severity, OrderStatus, BreakpointType, AnalysisReport
from .cascade_extractor import CascadeExtractor
from .graph_builder import GraphBuilder
from .breakpoint_detector import BreakpointDetector
from .llm_reporter import LLMReporter
from .simulator import Simulator
from .html_reporter import HTMLReporter

__all__ = [
    "Order",
    "Cascade",
    "CascadeLink",
    "Breakpoint",
    "OrderType",
    "OrderStatus",
    "BreakpointType",
    "Severity",
    "AnalysisReport",
    "CascadeExtractor",
    "GraphBuilder",
    "BreakpointDetector",
    "LLMReporter",
    "Simulator",
    "HTMLReporter",
]