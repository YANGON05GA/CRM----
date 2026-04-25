"""
数据库初始化与管理 - V2.0重构版
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from datetime import datetime, date, timedelta
import json
from models import Base, User, Customer, CustomerApproval, Product, PORecord, PIRecord, Order, OrderItem, Payment, OrderStatusHistory, OrderDocument, PaymentConfirm, Shipment, CreditHistory, InventoryRequest
from config import DATABASE_URL

# 创建数据库引擎
engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine)


def init_db():
    """初始化数据库"""
    Base.metadata.create_all(engine)
    print("数据库表创建完成")


def reset_database(load_demo=False):
    """重置数据库 - 清空所有数据并重新初始化

    Args:
        load_demo: 是否加载演示数据，默认False（空白初始化）
    """
    Base.metadata.drop_all(engine)
    init_db()
    load_init_data(load_demo=load_demo)
    if load_demo:
        print("数据库已重置 - 包含演示数据")
    else:
        print("数据库已重置 - 空白状态")


def get_session():
    """获取数据库会话"""
    return SessionLocal()


def load_init_data(load_demo=False):
    """加载初始数据

    Args:
        load_demo: 是否加载演示数据，默认False（空白初始化）
    """
    session = get_session()

    # 检查是否已有数据
    if session.query(User).count() > 0:
        session.close()
        return

    # ==================== 创建基础用户（必须）====================
    users = [
        User(username="salesman1", password="123456", name="张业务", role="salesman"),
        User(username="manager1", password="123456", name="李经理", role="manager"),
        User(username="supply1", password="123456", name="王供应链", role="supply_chain"),
        User(username="finance1", password="123456", name="陈财务", role="finance"),
        User(username="admin", password="123456", name="系统管理员", role="admin"),
    ]
    session.add_all(users)
    session.commit()

    # 如果不需要演示数据，到此结束
    if not load_demo:
        session.close()
        print("数据库初始化完成 - 空白状态（仅基础用户）")
        return

    # ==================== 以下为演示数据 ====================
    print("正在加载演示数据...")

    # 创建产品
    products = [
        Product(sku="IVD-R001", name="COVID-19 Antigen Test Kit", specification="50 tests/box", unit="Box", standard_price=25.0, product_type="reagent", stock=5000),
        Product(sku="IVD-R002", name="Flu A+B Test Kit", specification="20 tests/box", unit="Box", standard_price=15.0, product_type="reagent", stock=3000),
        Product(sku="IVD-I001", name="Portable PCR Analyzer", specification="Model P-100", unit="Unit", standard_price=5000.0, product_type="instrument", stock=50),
    ]
    session.add_all(products)
    session.commit()

    # 创建客户（已审核通过）
    customers = [
        Customer(
            name="ABC Medical Supplies Ltd.",
            country="United States",
            address="123 Medical Drive, New York, NY 10001",
            contact_name="John Smith",
            contact_email="john@abcmedical.com",
            contact_phone="+1-212-555-1234",
            credit_score=85,
            credit_level="A",
            credit_limit=500000.0,
            payment_term="monthly_30",
            payment_days=30,
            status="active",
            created_by=1
        ),
        Customer(
            name="Euro Diagnostics GmbH",
            country="Germany",
            address="45 Diagnostic Str., Berlin 10115",
            contact_name="Hans Mueller",
            contact_email="hans@eurodiag.de",
            contact_phone="+49-30-1234567",
            credit_score=72,
            credit_level="B",
            credit_limit=200000.0,
            payment_term="monthly_60",
            payment_days=60,
            status="active",
            created_by=1
        ),
    ]
    session.add_all(customers)
    session.commit()

    # 创建PO记录
    po1 = PORecord(
        po_no="PO-20260423-001",
        customer_id=1,
        file_content="PO示例内容...",
        status="confirmed",
        created_by=1
    )
    session.add(po1)
    session.commit()

    # 创建PI记录（已审核通过）
    pi1 = PIRecord(
        pi_no="PI-20260423-001",
        po_id=po1.id,
        customer_id=1,
        pi_date=date.today(),
        status="approved",
        total_amount=12500.0,
        currency="USD",
        items=json.dumps([
            {"product_name": "COVID-19 Antigen Test Kit", "sku": "IVD-R001", "quantity": 500, "unit_price": 25.0, "amount": 12500.0}
        ]),
        delivery_address="123 Medical Drive, New York, NY 10001",
        approved_by=2,
        approved_at=datetime.now(),
        created_by=1
    )
    session.add(pi1)
    session.commit()

    # 创建订单
    order1 = Order(
        order_no="ORD-20260423-001",
        pi_id=pi1.id,
        customer_id=1,
        order_date=date.today(),
        status="created",
        total_amount=12500.0,
        currency="USD",
        delivery_address="123 Medical Drive, New York, NY 10001",
        created_by=1
    )
    session.add(order1)
    session.commit()

    # 创建订单明细
    order_item1 = OrderItem(
        order_id=order1.id,
        product_id=1,
        product_name="COVID-19 Antigen Test Kit",
        sku="IVD-R001",
        quantity=500,
        unit_price=25.0,
        amount=12500.0
    )
    session.add(order_item1)
    session.commit()

    session.close()
    print("初始数据加载完成 - 包含完整业务流程演示")


if __name__ == "__main__":
    init_db()
    load_init_data(load_demo=False)  # 默认空白初始化