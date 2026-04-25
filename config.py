"""
配置管理
"""
import os

# AI API配置
AI_API_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
AI_API_KEY = "YOUR_API_KEY_HERE"  # 请替换为实际的API密钥
AI_MODEL = "qwen-plus"

# 数据库配置
DATABASE_URL = "sqlite:///crm_database.db"

# 角色定义
ROLES = {
    "salesman": "海外业务员",
    "manager": "经理",
    "supply_chain": "供应链业务员",
    "finance": "财务人员",
    "admin": "系统管理员"
}

# 订单状态定义
ORDER_STATUS = {
    "pending": "待审核",
    "approved": "已审核",
    "producing": "生产中",
    "ready_ship": "待发货",
    "shipping": "运输中",
    "delivered": "已签收",
    "pending_payment": "待回款",
    "completed": "已完成",
    "cancelled": "已取消"
}

# PI状态定义
PI_STATUS = {
    "draft": "草稿",
    "pending_approval": "待审核",
    "approved": "已通过",
    "rejected": "已拒绝"
}

# 信用等级定义
CREDIT_LEVELS = {
    "A": {"min": 80, "label": "优质客户", "color": "green"},
    "B": {"min": 60, "label": "正常客户", "color": "blue"},
    "C": {"min": 40, "label": "关注客户", "color": "orange"},
    "D": {"min": 0, "label": "高风险客户", "color": "red"}
}

# 账期类型
PAYMENT_TERMS = {
    "prepaid": "预付款",
    "monthly_30": "月结30天",
    "monthly_60": "月结60天",
    "monthly_90": "月结90天",
    "lc": "信用证"
}
