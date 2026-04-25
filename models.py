"""
数据模型定义 - V2.0重构版
"""
from sqlalchemy import Column, Integer, String, Float, DateTime, Text, ForeignKey, Date, Boolean
from sqlalchemy.orm import relationship, declarative_base
from datetime import datetime

Base = declarative_base()


class User(Base):
    """用户表"""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False)
    password = Column(String(100), nullable=False)
    name = Column(String(100), nullable=False)
    role = Column(String(20), nullable=False)  # salesman, manager, supply_chain, finance, admin
    created_at = Column(DateTime, default=datetime.now)


class Customer(Base):
    """客户表"""
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    customer_code = Column(String(50), unique=True)  # 客户编码，自动生成
    name = Column(String(200), nullable=False)
    country = Column(String(50))
    default_address = Column(String(500))  # 默认交货地址
    credit_score = Column(Integer, default=70)
    credit_level = Column(String(10), default='B')
    credit_limit = Column(Float, default=100000.0)
    payment_term = Column(String(20), default='monthly_30')
    payment_days = Column(Integer, default=30)
    default_currency = Column(String(10), default='USD')  # 默认币种
    status = Column(String(20), default='pending_approval')  # pending_approval, active, inactive
    created_by = Column(Integer, ForeignKey('users.id'))
    created_at = Column(DateTime, default=datetime.now)

    # 关联
    orders = relationship("Order", back_populates="customer")
    payments = relationship("Payment", back_populates="customer")
    creator = relationship("User", foreign_keys=[created_by])
    approvals = relationship("CustomerApproval", back_populates="customer")


class CustomerApproval(Base):
    """客户审批表"""
    __tablename__ = "customer_approvals"

    id = Column(Integer, primary_key=True, autoincrement=True)
    customer_id = Column(Integer, ForeignKey('customers.id'), nullable=False)
    approval_type = Column(String(20), nullable=False)  # create, modify
    status = Column(String(20), nullable=False, default='pending')  # pending, approved, rejected
    requested_by = Column(Integer, ForeignKey('users.id'), nullable=False)
    requested_at = Column(DateTime, nullable=False, default=datetime.now)
    approved_by = Column(Integer, ForeignKey('users.id'))
    approved_at = Column(DateTime)
    reject_reason = Column(String(500))
    old_data = Column(Text)  # JSON格式，仅modify类型
    new_data = Column(Text, nullable=False)  # JSON格式

    # 关联
    customer = relationship("Customer", back_populates="approvals")
    requester = relationship("User", foreign_keys=[requested_by])
    approver = relationship("User", foreign_keys=[approved_by])


class Product(Base):
    """产品表"""
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, autoincrement=True)
    sku = Column(String(50), unique=True, nullable=False)
    name = Column(String(200), nullable=False)
    specification = Column(String(200))
    unit = Column(String(20), default='PCS')
    standard_price = Column(Float, default=0.0)
    product_type = Column(String(20))  # reagent, instrument
    stock = Column(Integer, default=0)
    status = Column(String(20), default='active')
    created_at = Column(DateTime, default=datetime.now)


class PORecord(Base):
    """PO记录表"""
    __tablename__ = "po_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    po_no = Column(String(50), unique=True, nullable=False)  # PO-YYYYMMDD-序号
    customer_id = Column(Integer, ForeignKey('customers.id'))
    file_name = Column(String(200))
    file_content = Column(Text)  # 存储PO文本内容
    parse_result = Column(Text)  # JSON格式的解析结果
    confidence_scores = Column(Text)  # JSON格式的置信度
    status = Column(String(20), default='draft')  # draft, parsed, confirmed, pi_generated
    created_by = Column(Integer, ForeignKey('users.id'))
    created_at = Column(DateTime, default=datetime.now)

    # 关联
    customer = relationship("Customer")
    pi_records = relationship("PIRecord", back_populates="po_record")


class PIRecord(Base):
    """PI记录表"""
    __tablename__ = "pi_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    pi_no = Column(String(50), unique=True, nullable=False)
    po_id = Column(Integer, ForeignKey('po_records.id'))
    customer_id = Column(Integer, ForeignKey('customers.id'))
    pi_date = Column(Date)
    status = Column(String(20), default='draft')  # draft, pending_confirm, confirmed, pending_approval, approved, rejected
    pdf_path = Column(String(500))  # PI PDF文件路径
    total_amount = Column(Float, default=0.0)
    currency = Column(String(10), default='USD')
    items = Column(Text)  # JSON格式存储订单明细
    delivery_address = Column(String(500))
    delivery_date = Column(Date)
    payment_term = Column(String(20))
    remarks = Column(Text)
    custom_fields = Column(Text)  # JSON格式存储自定义字段
    confirmed_at = Column(DateTime)  # 客户确认时间
    confirmed_by = Column(Integer, ForeignKey('users.id'))  # 确认人
    confirm_attachments = Column(Text)  # JSON格式，存储确认附件路径列表
    approved_by = Column(Integer, ForeignKey('users.id'))
    approved_at = Column(DateTime)
    reject_reason = Column(String(500))
    created_by = Column(Integer, ForeignKey('users.id'))
    created_at = Column(DateTime, default=datetime.now)

    # 关联
    customer = relationship("Customer")
    po_record = relationship("PORecord", back_populates="pi_records")
    orders = relationship("Order", back_populates="pi_record")
    confirmer = relationship("User", foreign_keys=[confirmed_by])
    approver = relationship("User", foreign_keys=[approved_by])
    creator = relationship("User", foreign_keys=[created_by])


class Order(Base):
    """订单表"""
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_no = Column(String(50), unique=True, nullable=False)
    pi_id = Column(Integer, ForeignKey('pi_records.id'))
    customer_id = Column(Integer, ForeignKey('customers.id'))
    order_date = Column(Date)
    status = Column(String(50), default='created')  # created, oqc_submitted, production_confirmed, documents_generated, documents_pending_approval, documents_approved, documents_rejected, payment_confirmed, ready_to_ship, shipped, delivered, completed
    total_amount = Column(Float, default=0.0)
    currency = Column(String(10), default='USD')
    delivery_address = Column(String(500))
    expected_delivery_date = Column(Date)  # 预计交付期
    actual_delivery_date = Column(Date)  # 实际交付期
    oqc_report_path = Column(String(500))  # OQC报告路径
    # 账期相关字段
    departure_date = Column(DateTime)  # 离港日期时间
    due_date = Column(Date)  # 账期到期日
    payment_status = Column(String(20), default='pending')  # pending, on_credit, paid, overdue
    created_by = Column(Integer, ForeignKey('users.id'))
    created_at = Column(DateTime, default=datetime.now)

    # 关联
    customer = relationship("Customer", back_populates="orders")
    pi_record = relationship("PIRecord", back_populates="orders")
    items = relationship("OrderItem", back_populates="order")
    payments = relationship("Payment", back_populates="order")
    status_history = relationship("OrderStatusHistory", back_populates="order")
    documents = relationship("OrderDocument", back_populates="order")
    payment_confirms = relationship("PaymentConfirm", back_populates="order")
    shipments = relationship("Shipment", back_populates="order")


class OrderItem(Base):
    """订单明细表"""
    __tablename__ = "order_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey('orders.id'))
    product_id = Column(Integer, ForeignKey('products.id'))
    product_name = Column(String(200))
    sku = Column(String(50))
    quantity = Column(Integer, default=1)
    unit_price = Column(Float, default=0.0)
    amount = Column(Float, default=0.0)

    # 关联
    order = relationship("Order", back_populates="items")
    product = relationship("Product")


class OrderStatusHistory(Base):
    """订单状态历史表"""
    __tablename__ = "order_status_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey('orders.id'))
    status = Column(String(50))
    remark = Column(String(500))
    updated_by = Column(Integer, ForeignKey('users.id'))
    updated_at = Column(DateTime, default=datetime.now)

    # 关联
    order = relationship("Order", back_populates="status_history")


class OrderDocument(Base):
    """订单单据表"""
    __tablename__ = "order_documents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey('orders.id'), nullable=False)
    document_type = Column(String(50), nullable=False)  # PL, CI, customs_declaration, contract
    document_no = Column(String(50), unique=True, nullable=False)
    document_path = Column(String(500))
    status = Column(String(20), nullable=False, default='draft')  # draft, pending_approval, approved, rejected
    generated_at = Column(DateTime, nullable=False, default=datetime.now)
    approved_by = Column(Integer, ForeignKey('users.id'))
    approved_at = Column(DateTime)
    reject_reason = Column(String(500))

    # 关联
    order = relationship("Order", back_populates="documents")
    approver = relationship("User", foreign_keys=[approved_by])


class Payment(Base):
    """回款记录表"""
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    payment_no = Column(String(50), unique=True, nullable=False)
    customer_id = Column(Integer, ForeignKey('customers.id'))
    order_id = Column(Integer, ForeignKey('orders.id'))
    amount = Column(Float, nullable=False)
    currency = Column(String(10), default='USD')
    payment_date = Column(Date)
    bank_reference = Column(String(100))
    status = Column(String(20), default='pending')  # pending, verified
    verified_by = Column(Integer, ForeignKey('users.id'))
    verified_at = Column(DateTime)
    created_by = Column(Integer, ForeignKey('users.id'))
    created_at = Column(DateTime, default=datetime.now)

    # 关联
    customer = relationship("Customer", back_populates="payments")
    order = relationship("Order", back_populates="payments")


class PaymentConfirm(Base):
    """货款确认表"""
    __tablename__ = "payment_confirms"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey('orders.id'), nullable=False)
    confirm_type = Column(String(50), nullable=False)  # payment_received, credit_approved
    amount = Column(Float)
    currency = Column(String(10))
    payment_date = Column(Date)
    bank_reference = Column(String(100))
    credit_limit_used = Column(Float)
    status = Column(String(20), nullable=False, default='confirmed')  # confirmed
    confirmed_by = Column(Integer, ForeignKey('users.id'), nullable=False)
    confirmed_at = Column(DateTime, nullable=False, default=datetime.now)
    remarks = Column(String(500))

    # 关联
    order = relationship("Order", back_populates="payment_confirms")
    confirmer = relationship("User", foreign_keys=[confirmed_by])


class Shipment(Base):
    """发货记录表"""
    __tablename__ = "shipments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey('orders.id'), nullable=False)
    shipment_no = Column(String(50), unique=True, nullable=False)
    status = Column(String(20), nullable=False, default='pending')  # pending, shipped, delivered
    shipped_at = Column(DateTime)
    delivered_at = Column(DateTime)
    tracking_no = Column(String(100))
    created_by = Column(Integer, ForeignKey('users.id'), nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.now)

    # 关联
    order = relationship("Order", back_populates="shipments")
    creator = relationship("User", foreign_keys=[created_by])


class CreditHistory(Base):
    """信用评分历史表"""
    __tablename__ = "credit_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    customer_id = Column(Integer, ForeignKey('customers.id'))
    score = Column(Integer)
    level = Column(String(10))
    payment_rate = Column(Float)  # 准时回款率
    overdue_days = Column(Integer)  # 平均逾期天数
    total_orders = Column(Integer)  # 总订单数
    total_amount = Column(Float)  # 总金额
    evaluated_at = Column(DateTime, default=datetime.now)

    # 关联
    customer = relationship("Customer")


class InventoryRequest(Base):
    """出入库申请表"""
    __tablename__ = "inventory_requests"

    id = Column(Integer, primary_key=True, autoincrement=True)
    request_no = Column(String(50), unique=True, nullable=False)
    request_type = Column(String(20), nullable=False)  # 'inbound' 或 'outbound'
    order_id = Column(Integer, ForeignKey('orders.id'))
    product_id = Column(Integer, ForeignKey('products.id'))
    quantity = Column(Integer, nullable=False)
    reason = Column(String(500))
    status = Column(String(20), default='pending')  # pending, approved, rejected
    requested_by = Column(Integer, ForeignKey('users.id'))
    requested_at = Column(DateTime, default=datetime.now)
    approved_by = Column(Integer, ForeignKey('users.id'))
    approved_at = Column(DateTime)
    reject_reason = Column(String(500))

    # 关联
    order = relationship("Order")
    product = relationship("Product")
    requester = relationship("User", foreign_keys=[requested_by])
    approver = relationship("User", foreign_keys=[approved_by])
