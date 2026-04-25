"""
信用评分服务
"""
from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy.orm import Session
from models import Customer, Order, Payment
from config import CREDIT_LEVELS


def calculate_credit_score(session: Session, customer_id: int) -> dict:
    """
    计算客户信用评分

    评分维度：
    - 回款历史 (65%): 准时回款率、平均逾期天数、最大逾期天数、坏账记录
    - 交易特征 (20%): 年度订单金额、订单频次
    - 客户属性 (15%): 合作年限、客户规模

    Args:
        session: 数据库会话
        customer_id: 客户ID

    Returns:
        dict: 评分结果
    """
    customer = session.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        return {"error": "客户不存在"}

    # 获取客户订单
    orders = session.query(Order).filter(Order.customer_id == customer_id).all()
    order_ids = [o.id for o in orders]

    # 获取回款记录
    payments = session.query(Payment).filter(Payment.customer_id == customer_id).all()

    # 计算各项指标
    now = datetime.now()

    # 1. 回款历史指标
    total_orders = len(orders)
    completed_orders = len([o for o in orders if o.status == "completed"])
    on_time_payments = 0
    total_payments = len(payments)
    overdue_days_list = []

    for payment in payments:
        if payment.status == "verified" and payment.order:
            order = payment.order
            if order.delivery_date:
                # 计算实际回款天数
                payment_date = payment.payment_date or payment.created_at.date()
                expected_date = order.delivery_date + timedelta(days=customer.payment_days)
                actual_days = (payment_date - order.delivery_date).days
                if actual_days <= customer.payment_days:
                    on_time_payments += 1
                else:
                    overdue_days_list.append(actual_days - customer.payment_days)

    payment_rate = on_time_payments / total_payments if total_payments > 0 else 0.8
    avg_overdue_days = sum(overdue_days_list) / len(overdue_days_list) if overdue_days_list else 0
    max_overdue_days = max(overdue_days_list) if overdue_days_list else 0

    # 2. 交易特征指标
    yearly_orders = [o for o in orders if o.order_date and
                     (now.date() - o.order_date).days <= 365]
    yearly_amount = sum(o.total_amount or 0 for o in yearly_orders)
    order_frequency = len(yearly_orders)

    # 3. 客户属性指标
    cooperation_years = 0
    if customer.created_at:
        cooperation_years = (now - customer.created_at).days / 365

    # 计算加权得分
    scores = {}

    # 回款历史得分 (65%)
    # 准时回款率 (25%)
    scores['payment_rate'] = payment_rate * 100
    payment_rate_score = payment_rate * 25

    # 平均逾期天数 (15%)
    if avg_overdue_days == 0:
        overdue_score = 15
    elif avg_overdue_days <= 7:
        overdue_score = 12
    elif avg_overdue_days <= 15:
        overdue_score = 8
    elif avg_overdue_days <= 30:
        overdue_score = 4
    else:
        overdue_score = 0

    # 最大逾期天数 (10%)
    if max_overdue_days == 0:
        max_overdue_score = 10
    elif max_overdue_days <= 15:
        max_overdue_score = 7
    elif max_overdue_days <= 30:
        max_overdue_score = 4
    elif max_overdue_days <= 60:
        max_overdue_score = 2
    else:
        max_overdue_score = 0

    # 坏账记录 (15%) - 简化处理，假设无坏账
    bad_debt_score = 15

    history_score = payment_rate_score + overdue_score + max_overdue_score + bad_debt_score

    # 交易特征得分 (20%)
    # 年度订单金额 (10%)
    if yearly_amount >= 500000:
        amount_score = 10
    elif yearly_amount >= 200000:
        amount_score = 7
    elif yearly_amount >= 50000:
        amount_score = 5
    else:
        amount_score = 3

    # 订单频次 (5%)
    if order_frequency >= 20:
        freq_score = 5
    elif order_frequency >= 10:
        freq_score = 3
    elif order_frequency >= 5:
        freq_score = 2
    else:
        freq_score = 1

    # 订单增长 (5%) - 简化处理
    growth_score = 3

    transaction_score = amount_score + freq_score + growth_score

    # 客户属性得分 (15%)
    # 合作年限 (5%)
    if cooperation_years >= 3:
        years_score = 5
    elif cooperation_years >= 1:
        years_score = 3
    else:
        years_score = 1

    # 客户规模 (5%) - 简化处理
    scale_score = 3

    # 行业风险 (5%) - 简化处理
    industry_score = 4

    attribute_score = years_score + scale_score + industry_score

    # 总分
    total_score = int(history_score + transaction_score + attribute_score)
    total_score = max(0, min(100, total_score))  # 限制在0-100

    # 确定信用等级
    credit_level = "D"
    for level, info in CREDIT_LEVELS.items():
        if total_score >= info["min"]:
            credit_level = level
            break

    return {
        "total_score": total_score,
        "credit_level": credit_level,
        "details": {
            "payment_rate": round(payment_rate * 100, 1),
            "avg_overdue_days": round(avg_overdue_days, 1),
            "max_overdue_days": max_overdue_days,
            "yearly_orders": len(yearly_orders),
            "yearly_amount": round(yearly_amount, 2),
            "cooperation_years": round(cooperation_years, 1),
        },
        "score_breakdown": {
            "history_score": round(history_score, 1),
            "transaction_score": round(transaction_score, 1),
            "attribute_score": round(attribute_score, 1),
        },
        "recommendations": get_credit_recommendations(total_score, payment_rate, avg_overdue_days)
    }


def get_credit_recommendations(score: int, payment_rate: float, avg_overdue: float) -> list:
    """获取信用建议"""
    recommendations = []

    if score >= 80:
        recommendations.append("优质客户，可给予充足信用额度")
    elif score >= 60:
        recommendations.append("正常客户，维持标准信用额度")
    elif score >= 40:
        recommendations.append("关注客户，建议降低信用额度30%")
        if avg_overdue > 10:
            recommendations.append("建议缩短账期")
    else:
        recommendations.append("高风险客户，建议要求预付款")
        recommendations.append("建议加强回款跟踪")

    if payment_rate < 0.7:
        recommendations.append("准时回款率偏低，建议加强催收")

    return recommendations


def update_customer_credit(session: Session, customer_id: int) -> bool:
    """更新客户信用评分"""
    result = calculate_credit_score(session, customer_id)

    if "error" in result:
        return False

    customer = session.query(Customer).filter(Customer.id == customer_id).first()
    if customer:
        customer.credit_score = result["total_score"]
        customer.credit_level = result["credit_level"]
        session.commit()
        return True

    return False
