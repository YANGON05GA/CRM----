"""
业务逻辑服务 - V2.1重构版
包含所有核心业务流程的实现
"""
from datetime import datetime, date
from database import get_session
from models import (
    User, Customer, CustomerApproval, Product, PORecord, PIRecord,
    Order, OrderItem, OrderStatusHistory, OrderDocument, PaymentConfirm, Shipment, InventoryRequest
)
import json
import os


# ==================== 编号生成相关 ====================

def generate_customer_code(session):
    """生成客户编码

    格式：CUS-YYYYMMDD-序号
    """
    today = date.today()
    count = session.query(Customer).filter(
        Customer.customer_code.like(f"CUS-{today.strftime('%Y%m%d')}-%")
    ).count()
    return f"CUS-{today.strftime('%Y%m%d')}-{count + 1:03d}"


# ==================== 客户审核相关 ====================

def create_customer_approval(session, customer_data, requested_by, approval_type='create'):
    """创建客户审批申请

    Args:
        session: 数据库会话
        customer_data: 客户数据（字典）
        requested_by: 申请人ID
        approval_type: 审批类型（create/modify）

    Returns:
        CustomerApproval对象
    """
    approval = CustomerApproval(
        customer_id=customer_data.get('customer_id'),
        approval_type=approval_type,
        status='pending',
        requested_by=requested_by,
        new_data=json.dumps(customer_data)
    )
    session.add(approval)
    session.commit()
    return approval


def approve_customer(session, approval_id, approved_by):
    """批准客户审批

    Args:
        session: 数据库会话
        approval_id: 审批ID
        approved_by: 审批人ID

    Returns:
        Customer对象
    """
    approval = session.query(CustomerApproval).filter(CustomerApproval.id == approval_id).first()
    if not approval:
        raise ValueError("审批记录不存在")

    approval.status = 'approved'
    approval.approved_by = approved_by
    approval.approved_at = datetime.now()

    customer_data = json.loads(approval.new_data)

    if approval.approval_type == 'create':
        # 更新现有客户状态为active
        customer = session.query(Customer).filter(Customer.id == approval.customer_id).first()
        if customer:
            customer.status = 'active'
            customer.customer_code = generate_customer_code(session)  # 生成客户编码
            # 更新客户信息
            customer.name = customer_data.get('name', customer.name)
            customer.country = customer_data.get('country', customer.country)
            customer.default_address = customer_data.get('default_address', customer.default_address)
            customer.credit_level = customer_data.get('credit_level', customer.credit_level)
            customer.payment_term = customer_data.get('payment_term', 'monthly_30')
            customer.payment_days = customer_data.get('payment_days', 30)
            customer.default_currency = customer_data.get('default_currency', 'USD')
        else:
            # 如果客户不存在（理论上不应该发生），创建新客户
            customer = Customer(
                customer_code=generate_customer_code(session),
                name=customer_data['name'],
                country=customer_data.get('country'),
                default_address=customer_data.get('default_address'),
                credit_level=customer_data.get('credit_level', 'B'),
                payment_term=customer_data.get('payment_term', 'monthly_30'),
                payment_days=customer_data.get('payment_days', 30),
                default_currency=customer_data.get('default_currency', 'USD'),
                status='active',
                created_by=approval.requested_by
            )
            session.add(customer)
            approval.customer_id = customer.id
    else:
        # 修改现有客户
        customer = session.query(Customer).filter(Customer.id == approval.customer_id).first()
        customer.name = customer_data.get('name', customer.name)
        customer.country = customer_data.get('country', customer.country)
        customer.default_address = customer_data.get('default_address', customer.default_address)
        customer.credit_level = customer_data.get('credit_level', customer.credit_level)
        customer.default_currency = customer_data.get('default_currency', customer.default_currency)

    session.commit()
    return customer


def reject_customer_approval(session, approval_id, approved_by, reject_reason):
    """拒绝客户审批

    Args:
        session: 数据库会话
        approval_id: 审批ID
        approved_by: 审批人ID
        reject_reason: 拒绝原因
    """
    approval = session.query(CustomerApproval).filter(CustomerApproval.id == approval_id).first()
    if not approval:
        raise ValueError("审批记录不存在")

    approval.status = 'rejected'
    approval.approved_by = approved_by
    approval.approved_at = datetime.now()
    approval.reject_reason = reject_reason

    if approval.approval_type == 'create':
        # 删除待审核的客户记录
        if approval.customer_id:
            customer = session.query(Customer).filter(Customer.id == approval.customer_id).first()
            if customer:
                session.delete(customer)

    session.commit()


# ==================== PO和PI相关 ====================

def generate_po_no(session):
    """生成PO编号

    格式：PO-YYYYMMDD-序号
    """
    today = date.today()
    count = session.query(PORecord).filter(
        PORecord.po_no.like(f"PO-{today.strftime('%Y%m%d')}-%")
    ).count()
    return f"PO-{today.strftime('%Y%m%d')}-{count + 1:03d}"


def generate_pi_no(session):
    """生成PI编号

    格式：PI-YYYYMMDD-序号
    """
    today = date.today()
    count = session.query(PIRecord).filter(
        PIRecord.pi_no.like(f"PI-{today.strftime('%Y%m%d')}-%")
    ).count()
    return f"PI-{today.strftime('%Y%m%d')}-{count + 1:03d}"


def create_pi_from_po(session, po_id, customer_id, items, delivery_address, delivery_date=None, custom_fields=None, created_by=None):
    """从PO创建PI

    Args:
        session: 数据库会话
        po_id: PO ID
        customer_id: 客户ID
        items: 产品明细（列表）
        delivery_address: 交货地址
        delivery_date: 交货日期
        custom_fields: 自定义字段
        created_by: 创建人ID

    Returns:
        PIRecord对象
    """
    pi_no = generate_pi_no(session)
    total_amount = sum(item.get('amount', 0) for item in items)

    pi = PIRecord(
        pi_no=pi_no,
        po_id=po_id,
        customer_id=customer_id,
        pi_date=date.today(),
        status='draft',
        total_amount=total_amount,
        currency='USD',
        items=json.dumps(items),
        delivery_address=delivery_address,
        delivery_date=delivery_date,
        custom_fields=json.dumps(custom_fields) if custom_fields else None,
        created_by=created_by
    )
    session.add(pi)

    # 更新PO状态
    if po_id:
        po = session.query(PORecord).filter(PORecord.id == po_id).first()
        if po:
            po.status = 'pi_generated'

    session.commit()
    return pi


def upload_confirm_attachments(session, pi_id, attachment_paths, confirmed_by):
    """上传客户确认附件

    Args:
        session: 数据库会话
        pi_id: PI ID
        attachment_paths: 附件路径列表
        confirmed_by: 确认人ID
    """
    pi = session.query(PIRecord).filter(PIRecord.id == pi_id).first()
    if not pi:
        raise ValueError("PI不存在")

    pi.confirm_attachments = json.dumps(attachment_paths)
    pi.confirmed_at = datetime.now()
    pi.confirmed_by = confirmed_by
    pi.status = 'confirmed'

    session.commit()


def approve_pi(session, pi_id, approved_by):
    """批准PI并自动创建订单

    Args:
        session: 数据库会话
        pi_id: PI ID
        approved_by: 审批人ID

    Returns:
        Order对象
    """
    pi = session.query(PIRecord).filter(PIRecord.id == pi_id).first()
    if not pi:
        raise ValueError("PI不存在")

    pi.status = 'approved'
    pi.approved_by = approved_by
    pi.approved_at = datetime.now()

    # 自动创建订单
    order = create_order_from_pi(session, pi)

    session.commit()
    return order


def reject_pi(session, pi_id, approved_by, reject_reason):
    """拒绝PI

    Args:
        session: 数据库会话
        pi_id: PI ID
        approved_by: 审批人ID
        reject_reason: 拒绝原因
    """
    pi = session.query(PIRecord).filter(PIRecord.id == pi_id).first()
    if not pi:
        raise ValueError("PI不存在")

    pi.status = 'rejected'
    pi.approved_by = approved_by
    pi.approved_at = datetime.now()
    pi.reject_reason = reject_reason

    session.commit()


# ==================== 订单相关 ====================

def generate_order_no(session):
    """生成订单编号

    格式：ORD-YYYYMMDD-序号
    """
    today = date.today()
    count = session.query(Order).filter(
        Order.order_no.like(f"ORD-{today.strftime('%Y%m%d')}-%")
    ).count()
    return f"ORD-{today.strftime('%Y%m%d')}-{count + 1:03d}"


def check_inventory(session, items):
    """检查库存是否充足

    Args:
        session: 数据库会话
        items: 订单明细列表 [{'sku': 'xxx', 'quantity': 10}, ...]

    Returns:
        (bool, list): (是否充足, 不足信息列表)
    """
    insufficient = []
    for item in items:
        sku = item.get('sku', '')
        quantity = item.get('quantity', 1)
        product = session.query(Product).filter(Product.sku == sku).first()
        if product:
            if product.stock < quantity:
                insufficient.append({
                    'product_name': product.name,
                    'sku': sku,
                    'current_stock': product.stock,
                    'required': quantity
                })
        else:
            insufficient.append({
                'product_name': item.get('product_name', '未知产品'),
                'sku': sku,
                'current_stock': 0,
                'required': quantity
            })
    return len(insufficient) == 0, insufficient


def deduct_inventory(session, order_id, items, operator_id):
    """扣减库存

    Args:
        session: 数据库会话
        order_id: 订单ID
        items: 订单明细列表
        operator_id: 操作人ID
    """
    for item in items:
        sku = item.get('sku', '')
        quantity = item.get('quantity', 1)
        product = session.query(Product).filter(Product.sku == sku).first()
        if product:
            product.stock -= quantity
            # 记录库存变动
            inventory_req = InventoryRequest(
                request_no=f"OUT-{date.today().strftime('%Y%m%d')}-{order_id}",
                request_type='outbound',
                order_id=order_id,
                product_id=product.id,
                quantity=quantity,
                reason=f'订单出库',
                status='approved',
                requested_by=operator_id,
                approved_by=operator_id,
                approved_at=datetime.now()
            )
            session.add(inventory_req)


def create_order_from_pi(session, pi):
    """从PI创建订单

    Args:
        session: 数据库会话
        pi: PIRecord对象

    Returns:
        Order对象

    Raises:
        ValueError: 库存不足时抛出异常
    """
    # 检查库存
    if pi.items:
        items = json.loads(pi.items)
        is_sufficient, insufficient_info = check_inventory(session, items)
        if not is_sufficient:
            error_msg = "库存不足：\n" + "\n".join([
                f"- {info['product_name']}({info['sku']}): 当前库存 {info['current_stock']}，需要 {info['required']}"
                for info in insufficient_info
            ])
            raise ValueError(error_msg)

    order_no = generate_order_no(session)

    order = Order(
        order_no=order_no,
        pi_id=pi.id,
        customer_id=pi.customer_id,
        order_date=date.today(),
        status='created',
        total_amount=pi.total_amount,
        currency=pi.currency,
        delivery_address=pi.delivery_address,
        created_by=pi.created_by
    )
    session.add(order)
    session.flush()  # 先flush获取order.id

    # 创建订单明细
    if pi.items:
        items = json.loads(pi.items)
        for item in items:
            order_item = OrderItem(
                order_id=order.id,
                product_name=item.get('product_name', ''),
                sku=item.get('sku', ''),
                quantity=item.get('quantity', 1),
                unit_price=item.get('unit_price', 0),
                amount=item.get('amount', 0)
            )
            session.add(order_item)

        # 扣减库存
        deduct_inventory(session, order.id, items, pi.created_by)

    # 记录状态历史
    history = OrderStatusHistory(
        order_id=order.id,
        status='created',
        remark='订单创建',
        updated_by=pi.created_by
    )
    session.add(history)

    # 生成合同单
    generate_contract(session, order)

    return order


def submit_oqc_and_delivery_date(session, order_id, oqc_report_path, expected_delivery_date, submitted_by):
    """供应链提交OQC和预计交付期

    Args:
        session: 数据库会话
        order_id: 订单ID
        oqc_report_path: OQC报告路径
        expected_delivery_date: 预计交付日期
        submitted_by: 提交人ID
    """
    order = session.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise ValueError("订单不存在")

    order.oqc_report_path = oqc_report_path
    order.expected_delivery_date = expected_delivery_date
    order.status = 'oqc_submitted'

    history = OrderStatusHistory(
        order=order,
        status='oqc_submitted',
        remark=f'OQC报告已提交，预计交付期：{expected_delivery_date}',
        updated_by=submitted_by
    )
    session.add(history)

    session.commit()


def confirm_oqc_and_delivery(session, order_id, confirmed_by):
    """商务确认OQC和交付期

    Args:
        session: 数据库会话
        order_id: 订单ID
        confirmed_by: 确认人ID
    """
    order = session.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise ValueError("订单不存在")

    order.status = 'production_confirmed'

    history = OrderStatusHistory(
        order=order,
        status='production_confirmed',
        remark='商务已确认OQC和交付期',
        updated_by=confirmed_by
    )
    session.add(history)

    session.commit()


# ==================== 三大单相关 ====================

def generate_document_no(session, document_type):
    """生成单据编号

    格式：{类型}-YYYYMMDD-序号
    """
    today = date.today()
    prefix_map = {
        'PL': 'PL',
        'CI': 'CI',
        'customs_declaration': 'CUS',
        'contract': 'CON'
    }
    prefix = prefix_map.get(document_type, 'DOC')

    count = session.query(OrderDocument).filter(
        OrderDocument.document_no.like(f"{prefix}-{today.strftime('%Y%m%d')}-%")
    ).count()

    return f"{prefix}-{today.strftime('%Y%m%d')}-{count + 1:03d}"


def generate_three_documents(session, order_id, generated_by):
    """一键生成三大单（PL、CI、报关单）

    Args:
        session: 数据库会话
        order_id: 订单ID
        generated_by: 生成人ID

    Returns:
        三个OrderDocument对象的列表
    """
    order = session.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise ValueError("订单不存在")

    documents = []

    # 生成PL
    pl_doc = OrderDocument(
        order_id=order_id,
        document_type='PL',
        document_no=generate_document_no(session, 'PL'),
        status='draft',
        generated_at=datetime.now()
    )
    session.add(pl_doc)
    documents.append(pl_doc)

    # 生成CI
    ci_doc = OrderDocument(
        order_id=order_id,
        document_type='CI',
        document_no=generate_document_no(session, 'CI'),
        status='draft',
        generated_at=datetime.now()
    )
    session.add(ci_doc)
    documents.append(ci_doc)

    # 生成报关单
    customs_doc = OrderDocument(
        order_id=order_id,
        document_type='customs_declaration',
        document_no=generate_document_no(session, 'customs_declaration'),
        status='draft',
        generated_at=datetime.now()
    )
    session.add(customs_doc)
    documents.append(customs_doc)

    # 更新订单状态
    order.status = 'documents_generated'

    history = OrderStatusHistory(
        order=order,
        status='documents_generated',
        remark='三大单已生成',
        updated_by=generated_by
    )
    session.add(history)

    session.commit()
    return documents


def generate_contract(session, order):
    """生成合同单

    Args:
        session: 数据库会话
        order: Order对象
    """
    contract_doc = OrderDocument(
        order_id=order.id,
        document_type='contract',
        document_no=generate_document_no(session, 'contract'),
        status='approved',  # 合同单自动批准
        generated_at=datetime.now()
    )
    session.add(contract_doc)


def approve_documents(session, order_id, approved_by):
    """批准三大单

    Args:
        session: 数据库会话
        order_id: 订单ID
        approved_by: 审批人ID
    """
    order = session.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise ValueError("订单不存在")

    # 更新所有待审核的单据
    documents = session.query(OrderDocument).filter(
        OrderDocument.order_id == order_id,
        OrderDocument.status == 'draft'
    ).all()

    for doc in documents:
        doc.status = 'approved'
        doc.approved_by = approved_by
        doc.approved_at = datetime.now()

    # 更新订单状态
    order.status = 'documents_approved'

    history = OrderStatusHistory(
        order=order,
        status='documents_approved',
        remark='三大单已审核通过',
        updated_by=approved_by
    )
    session.add(history)

    session.commit()


def reject_documents(session, order_id, approved_by, reject_reason):
    """拒绝三大单

    Args:
        session: 数据库会话
        order_id: 订单ID
        approved_by: 审批人ID
        reject_reason: 拒绝原因
    """
    order = session.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise ValueError("订单不存在")

    # 更新所有待审核的单据
    documents = session.query(OrderDocument).filter(
        OrderDocument.order_id == order_id,
        OrderDocument.status == 'draft'
    ).all()

    for doc in documents:
        doc.status = 'rejected'
        doc.approved_by = approved_by
        doc.approved_at = datetime.now()
        doc.reject_reason = reject_reason

    # 更新订单状态
    order.status = 'documents_rejected'

    history = OrderStatusHistory(
        order=order,
        status='documents_rejected',
        remark=f'三大单被拒绝：{reject_reason}',
        updated_by=approved_by
    )
    session.add(history)

    session.commit()


# ==================== 货款确认相关 ====================

def confirm_payment(session, order_id, confirm_type, confirmed_by, amount=None, currency=None,
                    payment_date=None, bank_reference=None, credit_limit_used=None, remarks=None):
    """确认货款

    Args:
        session: 数据库会话
        order_id: 订单ID
        confirm_type: 确认类型（payment_received/credit_approved）
        confirmed_by: 确认人ID
        amount: 金额
        currency: 币种
        payment_date: 付款日期
        bank_reference: 银行流水号
        credit_limit_used: 使用的信用额度
        remarks: 备注
    """
    order = session.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise ValueError("订单不存在")

    payment_confirm = PaymentConfirm(
        order_id=order_id,
        confirm_type=confirm_type,
        amount=amount,
        currency=currency,
        payment_date=payment_date,
        bank_reference=bank_reference,
        credit_limit_used=credit_limit_used,
        confirmed_by=confirmed_by,
        remarks=remarks
    )
    session.add(payment_confirm)

    # 检查是否已满足发货条件
    if check_shipment_ready(session, order_id):
        order.status = 'ready_to_ship'
        history = OrderStatusHistory(
            order=order,
            status='ready_to_ship',
            remark='满足发货条件',
            updated_by=confirmed_by
        )
        session.add(history)

    session.commit()


def check_shipment_ready(session, order_id):
    """检查是否满足发货条件

    条件：
    - 三大单已审核通过
    - 财务已确认（货款确认 或 允许账期发货）

    Args:
        session: 数据库会话
        order_id: 订单ID

    Returns:
        bool
    """
    order = session.query(Order).filter(Order.id == order_id).first()
    if not order:
        return False

    # 检查三大单是否已审核通过
    if order.status != 'documents_approved':
        return False

    # 检查财务是否已确认
    # 1. 有货款确认记录
    payment_confirm = session.query(PaymentConfirm).filter(
        PaymentConfirm.order_id == order_id
    ).first()
    if payment_confirm:
        return True

    # 2. 或者订单已标记为账期状态（财务批准账期发货）
    if order.payment_status in ['on_credit', 'paid']:
        return True

    return False


# ==================== 发货相关 ====================

def generate_shipment_no(session):
    """生成发货单号

    格式：SHP-YYYYMMDD-序号
    """
    today = date.today()
    count = session.query(Shipment).filter(
        Shipment.shipment_no.like(f"SHP-{today.strftime('%Y%m%d')}-%")
    ).count()
    return f"SHP-{today.strftime('%Y%m%d')}-{count + 1:03d}"


def ship_order(session, order_id, shipped_by, departure_date=None):
    """发货

    Args:
        session: 数据库会话
        order_id: 订单ID
        shipped_by: 发货人ID
        departure_date: 离港日期时间（可选）
    """
    order = session.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise ValueError("订单不存在")

    if order.status != 'ready_to_ship':
        raise ValueError(f"订单状态不正确，当前状态: {order.status}，需要: ready_to_ship")

    # 处理离港日期和账期
    if departure_date:
        order.departure_date = departure_date

        # 如果客户有账期，计算due_date
        customer = order.customer
        if customer and customer.payment_days and customer.payment_days > 0:
            from datetime import timedelta
            # 确保payment_days是正整数
            payment_days = max(1, int(customer.payment_days))
            # 计算到期日：离港日期 + 账期天数
            order.due_date = departure_date.date() + timedelta(days=payment_days)
            order.payment_status = 'on_credit'  # 标记为账期中

    shipment = Shipment(
        order_id=order_id,
        shipment_no=generate_shipment_no(session),
        status='shipped',
        shipped_at=datetime.now(),
        created_by=shipped_by
    )
    session.add(shipment)

    order.status = 'shipped'

    remark = '已发货'
    if order.due_date:
        remark += f'，账期到期日: {order.due_date}'
    if order.departure_date:
        remark += f'，离港时间: {order.departure_date.strftime("%Y-%m-%d %H:%M")}'

    history = OrderStatusHistory(
        order_id=order.id,
        status='shipped',
        remark=remark,
        updated_by=shipped_by
    )
    session.add(history)

    session.commit()


def deliver_order(session, order_id, delivered_by):
    """签收

    Args:
        session: 数据库会话
        order_id: 订单ID
        delivered_by: 签收人ID
    """
    order = session.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise ValueError("订单不存在")

    shipment = session.query(Shipment).filter(Shipment.order_id == order_id).first()
    if shipment:
        shipment.status = 'delivered'
        shipment.delivered_at = datetime.now()

    order.status = 'delivered'

    history = OrderStatusHistory(
        order=order,
        status='delivered',
        remark='已签收',
        updated_by=delivered_by
    )
    session.add(history)

    session.commit()


def complete_order(session, order_id, completed_by):
    """完成订单

    Args:
        session: 数据库会话
        order_id: 订单ID
        completed_by: 完成人ID
    """
    order = session.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise ValueError("订单不存在")

    order.status = 'completed'
    order.payment_status = 'paid'  # 标记为已付款

    history = OrderStatusHistory(
        order=order,
        status='completed',
        remark='订单完成',
        updated_by=completed_by
    )
    session.add(history)

    session.commit()


# ==================== 账期管理相关 ====================

def get_payment_reminders(session, days_before=7):
    """获取账期提醒列表

    Args:
        session: 数据库会话
        days_before: 提前多少天提醒

    Returns:
        list: 需要提醒的订单列表
    """
    from datetime import timedelta

    today = date.today()
    reminder_date = today + timedelta(days=days_before)

    # 查询即将到期的账期订单
    orders = session.query(Order).filter(
        Order.payment_status == 'on_credit',
        Order.due_date <= reminder_date,
        Order.due_date >= today
    ).all()

    return orders


def get_overdue_orders(session):
    """获取逾期订单列表

    Args:
        session: 数据库会话

    Returns:
        list: 逾期订单列表
    """
    today = date.today()

    # 查询已逾期的账期订单
    orders = session.query(Order).filter(
        Order.payment_status == 'on_credit',
        Order.due_date < today
    ).all()

    # 更新逾期状态
    for order in orders:
        order.payment_status = 'overdue'

    session.commit()
    return orders


def confirm_payment_and_close_credit(session, order_id, confirmed_by, amount=None, payment_date=None, bank_reference=None):
    """确认回款并解除账期

    Args:
        session: 数据库会话
        order_id: 订单ID
        confirmed_by: 确认人ID
        amount: 付款金额
        payment_date: 付款日期
        bank_reference: 银行流水号
    """
    order = session.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise ValueError("订单不存在")

    # 创建付款确认记录
    payment_confirm = PaymentConfirm(
        order_id=order_id,
        confirm_type='payment_received',
        amount=amount or order.total_amount,
        currency=order.currency,
        payment_date=payment_date or date.today(),
        bank_reference=bank_reference,
        confirmed_by=confirmed_by,
        remarks='账期回款确认'
    )
    session.add(payment_confirm)

    # 更新订单状态
    order.payment_status = 'paid'

    history = OrderStatusHistory(
        order_id=order.id,
        status=order.status,
        remark='账期回款已确认',
        updated_by=confirmed_by
    )
    session.add(history)

    session.commit()
