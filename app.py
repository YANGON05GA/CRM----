"""
海外CRM系统 - V2.0重构版
完整业务流程实现
"""
import streamlit as st
from datetime import datetime, date
import sys
import os
import json

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from database import init_db, load_init_data, get_session, reset_database
from models import (
    User, Customer, CustomerApproval, Product, PORecord, PIRecord,
    Order, OrderItem, OrderStatusHistory, OrderDocument, PaymentConfirm, Shipment
)
from config import ROLES, ORDER_STATUS, PI_STATUS, CREDIT_LEVELS, PAYMENT_TERMS
from services.business_service import (
    create_customer_approval, approve_customer, reject_customer_approval,
    create_pi_from_po, upload_confirm_attachments, approve_pi, reject_pi,
    submit_oqc_and_delivery_date, confirm_oqc_and_delivery,
    generate_three_documents, approve_documents, reject_documents,
    confirm_payment, check_shipment_ready, ship_order, deliver_order, complete_order,
    get_payment_reminders, get_overdue_orders, confirm_payment_and_close_credit
)

# 页面配置
st.set_page_config(
    page_title="海外CRM系统 - V2.0",
    page_icon="🌐",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# 初始化数据库
@st.cache_resource
def init_database():
    init_db()
    load_init_data()

init_database()


# 角色权限配置 - V2.0
ROLE_PAGES = {
    "salesman": {
        "name": "海外业务员",
        "icon": "👨‍💼",
        "pages": ["客户管理", "PO上传", "PI管理", "订单跟踪", "账期提醒"]
    },
    "manager": {
        "name": "经理",
        "icon": "👔",
        "pages": ["审批中心", "订单管理", "数据统计"]
    },
    "supply_chain": {
        "name": "供应链业务员",
        "icon": "🏭",
        "pages": ["订单任务", "发货管理", "库存查看"]
    },
    "finance": {
        "name": "财务人员",
        "icon": "💰",
        "pages": ["货款确认", "回款管理"]
    },
    "admin": {
        "name": "系统管理员",
        "icon": "⚙️",
        "pages": ["用户管理", "产品管理", "系统配置"]
    }
}


def init_session_state():
    """初始化会话状态"""
    if "logged_in" not in st.session_state:
        st.session_state.logged_in = False
    if "current_user" not in st.session_state:
        st.session_state.current_user = None
    if "current_page" not in st.session_state:
        st.session_state.current_page = None


init_session_state()


def login(role: str):
    """登录"""
    session = get_session()
    user = session.query(User).filter(User.role == role).first()
    if user:
        st.session_state.logged_in = True
        st.session_state.current_user = {
            "id": user.id,
            "username": user.username,
            "name": user.name,
            "role": user.role
        }
        st.session_state.current_page = ROLE_PAGES[role]["pages"][0]
    session.close()
    st.rerun()


def logout():
    """退出登录"""
    st.session_state.logged_in = False
    st.session_state.current_user = None
    st.session_state.current_page = None
    st.rerun()


# ==================== 登录页面 ====================

def render_login_page():
    """渲染登录页面 - 角色选择"""
    st.markdown("""
    <style>
    .main-title {
        font-size: 3rem;
        font-weight: bold;
        text-align: center;
        color: #1f77b4;
        margin-bottom: 0.5rem;
    }
    .sub-title {
        font-size: 1.2rem;
        text-align: center;
        color: #666;
        margin-bottom: 2rem;
    }
    </style>
    """, unsafe_allow_html=True)

    st.markdown('<p class="main-title">🌐 海外CRM系统 V2.0</p>', unsafe_allow_html=True)
    st.markdown('<p class="sub-title">示例生物科技有限公司 - 海外业务管理平台</p>', unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("### 请选择您的角色进入系统")
    st.markdown("")

    # 角色选择卡片
    cols = st.columns(3)

    roles_display = [
        ("salesman", "👨‍💼", "海外业务员", "客户管理、PO上传、PI管理、订单跟踪"),
        ("manager", "👔", "经理", "审批中心、订单管理、数据统计"),
        ("supply_chain", "🏭", "供应链业务员", "订单任务、发货管理、库存查看"),
        ("finance", "💰", "财务人员", "货款确认、回款管理"),
        ("admin", "⚙️", "系统管理员", "用户管理、产品管理、系统配置"),
    ]

    for i, (role_key, icon, role_name, desc) in enumerate(roles_display):
        col = cols[i % 3]
        with col:
            with st.container():
                st.markdown(f"""
                <div style='text-align: center; padding: 1rem;'>
                    <div style='font-size: 3rem;'>{icon}</div>
                    <div style='font-size: 1.3rem; font-weight: bold; margin: 0.5rem 0;'>{role_name}</div>
                    <div style='font-size: 0.9rem; color: #666;'>{desc}</div>
                </div>
                """, unsafe_allow_html=True)
                if st.button(f"进入", key=f"login_{role_key}", use_container_width=True, type="primary"):
                    login(role_key)

    st.markdown("---")
    st.markdown("""
    <div style='text-align: center; color: #999; font-size: 0.9rem;'>
        V2.0 重构版 | © 2026 Demo Bioscience
    </div>
    """, unsafe_allow_html=True)


# ==================== 侧边栏 ====================

def render_sidebar():
    """渲染侧边栏"""
    current_user = st.session_state.get("current_user", {})
    role = current_user.get("role", "")
    role_config = ROLE_PAGES.get(role, {})

    with st.sidebar:
        # 用户信息
        st.markdown(f"### {role_config.get('icon', '👤')} {role_config.get('name', '用户')}")
        st.markdown(f"**{current_user.get('name', '')}**")
        st.markdown("---")

        # 导航菜单
        st.markdown("### 📋 功能菜单")
        pages = role_config.get("pages", [])
        for page in pages:
            page_icon = {
                "客户管理": "👥",
                "PO上传": "📤",
                "PI管理": "📄",
                "订单跟踪": "📦",
                "账期提醒": "⏰",
                "审批中心": "✅",
                "订单管理": "📋",
                "数据统计": "📊",
                "订单任务": "🏭",
                "发货管理": "🚚",
                "库存查看": "📦",
                "货款确认": "💰",
                "回款管理": "💵",
                "用户管理": "👥",
                "产品管理": "🧪",
                "系统配置": "⚙️"
            }.get(page, "📄")

            if st.button(f"{page_icon} {page}", key=f"nav_{page}", use_container_width=True):
                st.session_state.current_page = page
                st.rerun()

        st.markdown("---")
        if st.button("🚪 退出登录", use_container_width=True):
            logout()


# ==================== 页面路由 ====================

# 订单流程节点定义
ORDER_FLOW_STEPS = [
    ("PO上传", "po_uploaded"),
    ("PI生成", "pi_created"),
    ("客户确认", "pi_confirmed"),
    ("PI审核", "pi_approved"),
    ("订单创建", "created"),
    ("OQC提交", "oqc_submitted"),
    ("生产确认", "production_confirmed"),
    ("三大单生成", "documents_generated"),
    ("三大单审核", "documents_approved"),
    ("货款确认", "ready_to_ship"),
    ("发货", "shipped"),
    ("签收", "delivered"),
    ("完成", "completed"),
]

# 订单状态到流程节点的映射
STATUS_TO_STEP = {
    "created": 4,
    "oqc_submitted": 5,
    "production_confirmed": 6,
    "documents_generated": 7,
    "documents_approved": 8,
    "documents_rejected": 7,  # 回退到三大单生成
    "ready_to_ship": 9,
    "shipped": 10,
    "delivered": 11,
    "completed": 12,
}


def render_order_timeline(order_status: str, pi_status: str = None):
    """渲染订单流程时间轴

    Args:
        order_status: 订单状态
        pi_status: PI状态（可选）
    """
    # 确定当前步骤
    current_step = STATUS_TO_STEP.get(order_status, 0)

    # 如果PI状态存在，调整当前步骤
    if pi_status:
        if pi_status == "draft":
            current_step = 1
        elif pi_status in ["pending_confirm", "confirmed"]:
            current_step = 2 if pi_status == "pending_confirm" else 3
        elif pi_status == "approved":
            current_step = 4

    # 渲染时间轴
    cols = st.columns(len(ORDER_FLOW_STEPS))
    for i, (step_name, step_status) in enumerate(ORDER_FLOW_STEPS):
        with cols[i]:
            if i < current_step:
                # 已完成
                st.markdown(f"<div style='text-align: center;'>✅</div>", unsafe_allow_html=True)
                st.markdown(f"<div style='text-align: center; font-size: 0.7rem; color: green;'>{step_name}</div>", unsafe_allow_html=True)
            elif i == current_step:
                # 当前步骤
                st.markdown(f"<div style='text-align: center;'>🔵</div>", unsafe_allow_html=True)
                st.markdown(f"<div style='text-align: center; font-size: 0.7rem; color: #1f77b4; font-weight: bold;'>{step_name}</div>", unsafe_allow_html=True)
            else:
                # 未完成
                st.markdown(f"<div style='text-align: center;'>⚪</div>", unsafe_allow_html=True)
                st.markdown(f"<div style='text-align: center; font-size: 0.7rem; color: #999;'>{step_name}</div>", unsafe_allow_html=True)


def render_order_timeline_simple(order_status: str):
    """渲染简化版订单流程进度条

    Args:
        order_status: 订单状态
    """
    current_step = STATUS_TO_STEP.get(order_status, 0)
    total_steps = len(ORDER_FLOW_STEPS)
    progress = current_step / total_steps

    # 进度条
    st.progress(progress)

    # 当前状态文字
    if current_step < len(ORDER_FLOW_STEPS):
        current_name = ORDER_FLOW_STEPS[current_step][0]
        st.markdown(f"**当前阶段:** {current_name} ({current_step + 1}/{total_steps})")
    else:
        st.markdown(f"**已完成** ({total_steps}/{total_steps})")


def render_page_content():
    """渲染页面内容"""
    current_user = st.session_state.get("current_user", {})
    role = current_user.get("role", "")
    page = st.session_state.get("current_page", "")

    # 根据页面渲染对应内容
    if page == "客户管理":
        render_customer_management()
    elif page == "PO上传":
        render_po_upload()
    elif page == "PI管理":
        render_pi_management()
    elif page == "订单跟踪":
        render_order_tracking()
    elif page == "账期提醒":
        render_payment_reminder()
    elif page == "审批中心":
        render_approval_center()
    elif page == "订单管理":
        render_order_management()
    elif page == "数据统计":
        render_statistics()
    elif page == "订单任务":
        render_order_tasks()
    elif page == "发货管理":
        render_shipping_management()
    elif page == "库存查看":
        render_inventory()
    elif page == "货款确认":
        render_payment_confirmation()
    elif page == "回款管理":
        render_payment_management()
    elif page == "用户管理":
        render_user_management()
    elif page == "产品管理":
        render_product_management()
    elif page == "系统配置":
        render_system_config()
    else:
        render_dashboard()


# ==================== 业务员页面 ====================

def render_customer_management():
    """业务员 - 客户管理"""
    st.title("👥 客户管理")

    session = get_session()
    current_user = st.session_state.get("current_user", {})

    tab1, tab2 = st.tabs(["客户列表", "新增客户"])

    with tab1:
        # 搜索
        search = st.text_input("🔍 搜索客户", placeholder="输入客户名称")

        # 查询客户（包括待审核的）
        query = session.query(Customer).filter(Customer.created_by == current_user.get("id"))

        if search:
            query = query.filter(Customer.name.contains(search))

        customers = query.order_by(Customer.created_at.desc()).all()

        st.markdown(f"**共 {len(customers)} 个客户**")
        st.markdown("---")

        for customer in customers:
            status_emoji = {
                'pending_approval': '⏳',
                'active': '🟢',
                'inactive': '🔴'
            }.get(customer.status, '❓')

            status_text = {
                'pending_approval': '待审核',
                'active': '已通过',
                'inactive': '已停用'
            }.get(customer.status, customer.status)

            with st.expander(f"{status_emoji} **{customer.name}** - {customer.country} | {status_text}"):
                col1, col2 = st.columns(2)
                with col1:
                    st.markdown(f"""
                    - **客户编码:** {customer.customer_code or '待审核后生成'}
                    - **信用等级:** {customer.credit_level or 'B'}
                    - **信用额度:** ${customer.credit_limit:,.0f}
                    """)
                with col2:
                    st.markdown(f"""
                    - **默认交货地址:** {customer.default_address or 'N/A'}
                    - **账期:** {PAYMENT_TERMS.get(customer.payment_term, customer.payment_term)}
                    - **默认币种:** {customer.default_currency or 'USD'}
                    """)

                if customer.status == 'active':
                    col1, col2 = st.columns(2)
                    with col1:
                        if st.button("✏️ 编辑", key=f"edit_customer_{customer.id}", use_container_width=True):
                            st.session_state.edit_customer_id = customer.id
                            st.rerun()

    with tab2:
        st.markdown("#### 新增客户")
        st.info("💡 提交后需要Manager审核通过才能使用")

        with st.form("add_customer"):
            col1, col2 = st.columns(2)
            with col1:
                name = st.text_input("客户名称 *")
                country = st.text_input("国家 *")
                credit_level = st.selectbox("信用等级", ["A", "B", "C", "D"], index=1)

            with col2:
                default_currency = st.selectbox("默认币种", ["USD", "EUR", "GBP", "CNY"], index=0)
                payment_term = st.selectbox("账期", list(PAYMENT_TERMS.keys()), format_func=lambda x: PAYMENT_TERMS.get(x, x))
                default_address = st.text_area("默认交货地址")

            if st.form_submit_button("提交审核", type="primary"):
                if not name or not country:
                    st.error("❌ 请填写必填项(客户名称、国家)")
                else:
                    # 检查客户名称是否重复
                    existing = session.query(Customer).filter(Customer.name == name).first()
                    if existing:
                        st.error("❌ 客户名称已存在，请使用其他名称")
                    else:
                        customer_data = {
                            'name': name,
                            'country': country,
                            'credit_level': credit_level,
                            'default_address': default_address,
                            'default_currency': default_currency,
                            'payment_term': payment_term
                        }

                        # 创建客户（待审核状态）
                        customer = Customer(
                            name=name,
                            country=country,
                            credit_level=credit_level,
                            default_address=default_address,
                            default_currency=default_currency,
                            payment_term=payment_term,
                            status='pending_approval',
                            created_by=current_user.get("id")
                        )
                        session.add(customer)
                        session.commit()

                        # 创建审批记录（明确指定为create类型）
                        customer_data['customer_id'] = customer.id
                        create_customer_approval(session, customer_data, current_user.get("id"), approval_type='create')

                        st.success("✅ 客户创建成功，等待Manager审核")
                        st.rerun()

    session.close()


def render_po_upload():
    """业务员 - PO上传"""
    st.title("📤 PO上传")

    session = get_session()
    current_user = st.session_state.get("current_user", {})

    # 选择客户（仅显示已审核通过的）
    customers = session.query(Customer).filter(
        Customer.status == 'active',
        Customer.created_by == current_user.get("id")
    ).all()

    if not customers:
        st.warning("您还没有可用的客户，请先创建客户并等待审核通过")
        session.close()
        return

    customer_options = {c.id: f"{c.name} ({c.country})" for c in customers}
    selected_customer = st.selectbox("选择客户", options=list(customer_options.keys()),
                                      format_func=lambda x: customer_options.get(x, "选择客户"))

    st.markdown("---")

    # 选择输入方式
    input_method = st.radio("选择输入方式", ["🤖 AI解析PO文档", "✏️ 手动填写"], horizontal=True)

    if input_method == "🤖 AI解析PO文档":
        # AI解析方式
        st.markdown("**PO文档内容** (直接粘贴PO文本)")
        po_content = st.text_area("", height=300, placeholder="请粘贴PO文档内容...", key="po_content_ai")

        col1, col2 = st.columns(2)
        with col1:
            if st.button("📝 加载示例PO", use_container_width=True):
                from services.ai_service import generate_po_example
                st.session_state.example_po = generate_po_example()
                st.session_state.po_content_ai = st.session_state.example_po
                st.rerun()

        with col2:
            if st.button("🔍 AI解析PO", type="primary", use_container_width=True):
                if not po_content:
                    st.error("请输入PO内容")
                else:
                    with st.spinner("AI正在解析..."):
                        import asyncio
                        from services.ai_service import parse_po_document
                        result = asyncio.run(parse_po_document(po_content))
                        if result.get("success"):
                            st.session_state.parse_result = result
                            st.session_state.po_customer_id = selected_customer
                            st.success("解析成功！")
                            st.rerun()
                        else:
                            st.error(f"解析失败: {result.get('message')}")

        # 显示解析结果
        if st.session_state.get("parse_result"):
            st.markdown("---")
            st.markdown("### 📊 解析结果")
            result = st.session_state.parse_result
            data = result.get("data", {})

            items = data.get("items", [])
            if items:
                st.markdown("#### 产品明细")
                for i, item in enumerate(items):
                    st.markdown(f"{i+1}. {item.get('product_name', 'N/A')} x {item.get('quantity', 0)} @ ${item.get('unit_price', 0):,.2f}")

            if st.button("✅ 确认并创建PI", type="primary"):
                # 创建PI
                pi = create_pi_from_po(
                    session,
                    po_id=None,
                    customer_id=selected_customer,
                    items=items,
                    delivery_address=data.get("delivery_address", ""),
                    created_by=current_user.get("id")
                )

                st.success(f"PI已创建: {pi.pi_no}")
                st.session_state.parse_result = None
                st.rerun()

    else:
        # 手动填写方式
        st.markdown("### ✏️ 手动填写PI信息")

        # 获取产品列表
        products = session.query(Product).filter(Product.status == 'active').all()
        if not products:
            st.warning("暂无可用产品，请联系管理员添加产品")
            session.close()
            return

        product_options = {p.id: f"{p.name} ({p.sku}) - ${p.standard_price:,.2f}" for p in products}

        with st.form("manual_pi_form"):
            st.markdown("#### 基本信息")

            col1, col2 = st.columns(2)
            with col1:
                currency = st.selectbox("币种", ["USD", "EUR", "CNY", "JPY"])

            with col2:
                delivery_date = st.date_input("交货日期", value=None)

            delivery_address = st.text_area("交货地址 *", height=80)

            st.markdown("#### 产品明细")

            # 产品明细编辑
            items = []
            item_count = st.session_state.get("manual_item_count", 1)

            for i in range(item_count):
                st.markdown(f"**产品 {i+1}**")
                col1, col2 = st.columns(2)

                with col1:
                    selected_product = st.selectbox(
                        "选择产品",
                        options=list(product_options.keys()),
                        format_func=lambda x: product_options.get(x, "选择产品"),
                        key=f"manual_product_{i}_id"
                    )

                with col2:
                    quantity = st.number_input("数量", min_value=0, value=0, key=f"manual_product_{i}_qty")

                # 自动获取产品价格
                if selected_product and quantity > 0:
                    product = next((p for p in products if p.id == selected_product), None)
                    if product:
                        items.append({
                            "product_id": product.id,
                            "product_name": product.name,
                            "sku": product.sku,
                            "quantity": quantity,
                            "unit_price": product.standard_price,
                            "amount": quantity * product.standard_price
                        })
                        st.markdown(f"单价: **${product.standard_price:,.2f}** | 小计: **${quantity * product.standard_price:,.2f}**")

            # 新增产品按钮
            if st.form_submit_button("➕ 新增产品"):
                st.session_state.manual_item_count = item_count + 1
                st.rerun()

            # 计算总金额
            total_amount = sum(item["amount"] for item in items)

            st.markdown(f"**总金额:** ${total_amount:,.2f}")

            if st.form_submit_button("✅ 创建PI", type="primary"):
                if not delivery_address:
                    st.error("❌ 请填写交货地址")
                elif not items:
                    st.error("❌ 请至少添加一个产品")
                else:
                    pi = create_pi_from_po(
                        session,
                        po_id=None,
                        customer_id=selected_customer,
                        items=items,
                        delivery_address=delivery_address,
                        delivery_date=delivery_date,
                        created_by=current_user.get("id")
                    )

                    st.success(f"✅ PI已创建: {pi.pi_no}")
                    st.session_state.manual_item_count = 1
                    st.rerun()

    session.close()


def render_pi_management():
    """业务员 - PI管理"""
    st.title("📄 PI管理")

    session = get_session()
    current_user = st.session_state.get("current_user", {})

    pi_records = session.query(PIRecord).filter(
        PIRecord.created_by == current_user.get("id")
    ).order_by(PIRecord.created_at.desc()).all()

    if not pi_records:
        st.info("暂无PI记录")
    else:
        for pi in pi_records:
            status_emoji = {
                'draft': '📝',
                'pending_confirm': '⏳',
                'confirmed': '✅',
                'pending_approval': '⏳',
                'approved': '✅',
                'rejected': '❌'
            }.get(pi.status, '📄')

            status_text = {
                'draft': '草稿',
                'pending_confirm': '待客户确认',
                'confirmed': '客户已确认',
                'pending_approval': '待审核',
                'approved': '已通过',
                'rejected': '已拒绝'
            }.get(pi.status, pi.status)

            with st.expander(f"{status_emoji} **{pi.pi_no}** - {pi.customer.name if pi.customer else 'N/A'} - ${pi.total_amount:,.2f} - {status_text}"):
                st.markdown(f"- 创建时间: {pi.created_at.strftime('%Y-%m-%d %H:%M')}")
                st.markdown(f"- 交货地址: {pi.delivery_address or 'N/A'}")

                if pi.status == 'draft':
                    st.markdown("#### 操作")
                    st.info("请下载PI PDF发送给客户确认")

                    if st.button("📥 下载PI PDF", key=f"download_{pi.id}", type="primary"):
                        # 生成PDF（简化版）
                        st.success("PI PDF已生成（占位功能）")

                    # 上传确认附件
                    st.markdown("#### 上传客户确认附件")
                    uploaded_files = st.file_uploader("选择文件", type=['jpg', 'png', 'pdf'], accept_multiple_files=True, key=f"upload_{pi.id}")

                    if uploaded_files and st.button("确认并提交审核", key=f"confirm_{pi.id}"):
                        # 保存文件（简化版）
                        attachment_paths = [f"uploads/{f.name}" for f in uploaded_files]
                        upload_confirm_attachments(session, pi.id, attachment_paths, current_user.get("id"))
                        st.success("已提交审核")
                        st.rerun()

                elif pi.status == 'rejected':
                    st.error(f"拒绝原因: {pi.reject_reason}")

    session.close()


def render_order_tracking():
    """业务员 - 订单跟踪"""
    st.title("📦 订单跟踪")

    session = get_session()
    current_user = st.session_state.get("current_user", {})

    orders = session.query(Order).filter(
        Order.created_by == current_user.get("id")
    ).order_by(Order.created_at.desc()).all()

    if not orders:
        st.info("暂无订单")
    else:
        for order in orders:
            status_text = {
                'created': '已创建',
                'oqc_submitted': 'OQC已提交',
                'production_confirmed': '生产已确认',
                'documents_generated': '单据已生成',
                'documents_approved': '单据已通过',
                'documents_rejected': '单据被拒绝',
                'payment_confirmed': '货款已确认',
                'ready_to_ship': '可发货',
                'shipped': '已发货',
                'delivered': '已签收',
                'completed': '已完成'
            }.get(order.status, order.status)

            with st.expander(f"📦 **{order.order_no}** - {order.customer.name if order.customer else 'N/A'} - ${order.total_amount:,.2f} - {status_text}"):
                # 流程时间轴
                st.markdown("#### 订单流程")
                render_order_timeline(order.status)
                st.markdown("---")

                col1, col2 = st.columns(2)
                with col1:
                    st.markdown(f"- **客户:** {order.customer.name if order.customer else 'N/A'}")
                    st.markdown(f"- **订单日期:** {order.order_date}")
                    st.markdown(f"- **状态:** {status_text}")
                with col2:
                    st.markdown(f"- **预计交付期:** {order.expected_delivery_date or 'N/A'}")
                    st.markdown(f"- **交货地址:** {order.delivery_address or 'N/A'}")

                # 订单明细
                if order.items:
                    st.markdown("#### 产品明细")
                    for item in order.items:
                        st.markdown(f"- {item.product_name} ({item.sku}): {item.quantity} x ${item.unit_price:,.2f} = ${item.amount:,.2f}")

                # 商务确认OQC和交付期
                if order.status == 'oqc_submitted':
                    st.markdown("---")
                    st.markdown("#### 确认OQC和交付期")

                    if order.oqc_report_path:
                        st.markdown(f"OQC报告: {order.oqc_report_path}")

                    # 获取PI的预期交付日期
                    pi_record = order.pi_record
                    pi_delivery_date = pi_record.delivery_date if pi_record else None
                    supply_delivery_date = order.expected_delivery_date

                    col1, col2 = st.columns(2)
                    with col1:
                        st.markdown(f"- **PI预期交付日期:** {pi_delivery_date or 'N/A'}")
                    with col2:
                        st.markdown(f"- **供应链交付日期:** {supply_delivery_date or 'N/A'}")

                    # 校验交付日期
                    if pi_delivery_date and supply_delivery_date:
                        if supply_delivery_date > pi_delivery_date:
                            st.error(f"❌ 供应链交付日期({supply_delivery_date})晚于PI预期交付日期({pi_delivery_date})，无法接受！")
                            st.markdown("**操作:** 请联系供应链重新提供交付日期，或打回PI重新生成")

                            if st.button("🔙 打回PI重新生成", key=f"reject_pi_delivery_{order.id}"):
                                # 将PI状态改回draft，订单删除
                                if pi_record:
                                    pi_record.status = 'draft'
                                    order.status = 'cancelled'
                                    history = OrderStatusHistory(
                                        order_id=order.id,
                                        status='cancelled',
                                        remark=f'交付日期不满足要求，打回PI重新生成。PI要求:{pi_delivery_date}，供应链提供:{supply_delivery_date}',
                                        updated_by=current_user.get("id")
                                    )
                                    session.add(history)
                                    session.commit()
                                    st.success("✅ PI已打回，请重新生成")
                                    st.rerun()
                        else:
                            # 交付日期满足要求
                            days_diff = (pi_delivery_date - supply_delivery_date).days
                            st.success(f"✅ 交付日期校验通过（比PI预期早{days_diff}天）")

                            col1, col2 = st.columns(2)
                            with col1:
                                if st.button("✅ 确认接受", key=f"confirm_oqc_{order.id}", type="primary"):
                                    confirm_oqc_and_delivery(session, order.id, current_user.get("id"))
                                    st.success("✅ 已确认")
                                    st.rerun()
                            with col2:
                                if st.button("❌ 不接受", key=f"reject_oqc_{order.id}"):
                                    st.session_state[f"show_reject_reason_{order.id}"] = True
                                    st.rerun()

                            if st.session_state.get(f"show_reject_reason_{order.id}"):
                                reject_reason = st.text_area("拒绝原因", key=f"reject_reason_text_{order.id}")
                                if st.button("确认拒绝", key=f"confirm_reject_oqc_{order.id}"):
                                    order.status = 'created'  # 回退到created状态
                                    history = OrderStatusHistory(
                                        order_id=order.id,
                                        status='created',
                                        remark=f'商务拒绝OQC和交付期: {reject_reason}',
                                        updated_by=current_user.get("id")
                                    )
                                    session.add(history)
                                    session.commit()
                                    st.success("✅ 已拒绝，请供应链重新提供")
                                    st.rerun()
                    else:
                        st.warning("⚠️ 缺少交付日期信息")
                        if st.button("✅ 确认", key=f"confirm_oqc_no_check_{order.id}", type="primary"):
                            confirm_oqc_and_delivery(session, order.id, current_user.get("id"))
                            st.success("✅ 已确认")
                            st.rerun()

    session.close()


def render_payment_reminder():
    """业务员 - 账期提醒"""
    st.title("⏰ 账期提醒")

    session = get_session()
    current_user = st.session_state.get("current_user", {})

    tab1, tab2 = st.tabs(["即将到期", "已逾期"])

    # 即将到期的账期
    with tab1:
        reminder_orders = get_payment_reminders(session, days_before=7)

        if not reminder_orders:
            st.info("暂无即将到期的账期订单")
        else:
            st.warning(f"⚠️ 有 {len(reminder_orders)} 个订单账期即将到期，请及时提醒客户付款")
            st.markdown("---")

            for order in reminder_orders:
                days_left = (order.due_date - date.today()).days
                urgency = "🔴" if days_left <= 3 else ("🟡" if days_left <= 5 else "🟢")

                with st.expander(f"{urgency} **{order.order_no}** - {order.customer.name if order.customer else 'N/A'} - ${order.total_amount:,.2f} - 还剩{days_left}天"):
                    col1, col2 = st.columns(2)
                    with col1:
                        st.markdown(f"- **客户:** {order.customer.name if order.customer else 'N/A'}")
                        st.markdown(f"- **订单金额:** ${order.total_amount:,.2f}")
                        st.markdown(f"- **离港日期:** {order.departure_date.strftime('%Y-%m-%d %H:%M') if order.departure_date else 'N/A'}")
                    with col2:
                        st.markdown(f"- **账期天数:** {order.customer.payment_days if order.customer else 'N/A'}天")
                        st.markdown(f"- **到期日期:** {order.due_date}")
                        st.markdown(f"- **剩余天数:** {days_left}天")

                    st.markdown("---")
                    st.markdown("#### 📞 请及时联系客户提醒付款")

    # 已逾期的账期
    with tab2:
        overdue_orders = get_overdue_orders(session)

        if not overdue_orders:
            st.info("暂无逾期订单")
        else:
            st.error(f"🚨 有 {len(overdue_orders)} 个订单已逾期！请立即处理！")
            st.markdown("---")

            for order in overdue_orders:
                days_overdue = (date.today() - order.due_date).days

                with st.expander(f"🚨 **{order.order_no}** - {order.customer.name if order.customer else 'N/A'} - ${order.total_amount:,.2f} - 逾期{days_overdue}天"):
                    col1, col2 = st.columns(2)
                    with col1:
                        st.markdown(f"- **客户:** {order.customer.name if order.customer else 'N/A'}")
                        st.markdown(f"- **订单金额:** ${order.total_amount:,.2f}")
                        st.markdown(f"- **到期日期:** {order.due_date}")
                    with col2:
                        st.markdown(f"- **逾期天数:** {days_overdue}天")
                        st.markdown(f"- **逾期状态:** 🔴 已逾期")

                    st.markdown("---")
                    st.error("⚠️ 此订单已逾期，请立即联系客户催款并上报Manager")

    session.close()


# ==================== Manager页面 ====================

def render_approval_center():
    """Manager - 审批中心"""
    st.title("✅ 审批中心")

    session = get_session()

    tab1, tab2, tab3 = st.tabs(["客户审批", "PI审批", "三大单审批"])

    # 客户审批
    with tab1:
        pending_approvals = session.query(CustomerApproval).filter(
            CustomerApproval.status == 'pending'
        ).order_by(CustomerApproval.requested_at).all()

        if not pending_approvals:
            st.info("暂无待审批客户")
        else:
            for approval in pending_approvals:
                customer_data = json.loads(approval.new_data)

                with st.expander(f"⏳ **{customer_data.get('name')}** - {customer_data.get('country')} - {approval.approval_type}", expanded=True):
                    col1, col2 = st.columns(2)
                    with col1:
                        st.markdown(f"- **申请人:** {approval.requester.name if approval.requester else 'N/A'}")
                        st.markdown(f"- **申请时间:** {approval.requested_at.strftime('%Y-%m-%d %H:%M')}")
                    with col2:
                        st.markdown(f"- **信用等级:** {customer_data.get('credit_level', 'B')}")
                        st.markdown(f"- **默认币种:** {customer_data.get('default_currency', 'USD')}")

                    if customer_data.get('default_address'):
                        st.markdown(f"- **默认交货地址:** {customer_data.get('default_address')}")

                    st.markdown("---")
                    col1, col2 = st.columns(2)
                    with col1:
                        if st.button("✅ 批准", key=f"approve_customer_{approval.id}", type="primary"):
                            approve_customer(session, approval.id, st.session_state.current_user.get("id"))
                            st.success("✅ 已批准")
                            st.rerun()

                    with col2:
                        if st.button("❌ 拒绝", key=f"reject_customer_{approval.id}"):
                            st.session_state[f"show_reject_customer_{approval.id}"] = True
                            st.rerun()

                    if st.session_state.get(f"show_reject_customer_{approval.id}"):
                        reject_reason = st.text_input("拒绝原因", key=f"reject_reason_customer_{approval.id}")
                        if st.button("确认拒绝", key=f"confirm_reject_customer_{approval.id}"):
                            reject_customer_approval(session, approval.id, st.session_state.current_user.get("id"), reject_reason)
                            st.success("✅ 已拒绝")
                            st.rerun()

    # PI审批
    with tab2:
        pending_pi = session.query(PIRecord).filter(
            PIRecord.status == 'confirmed'
        ).order_by(PIRecord.created_at).all()

        if not pending_pi:
            st.info("暂无待审批PI")
        else:
            for pi in pending_pi:
                with st.expander(f"⏳ **{pi.pi_no}** - {pi.customer.name if pi.customer else 'N/A'} - ${pi.total_amount:,.2f}", expanded=True):
                    col1, col2 = st.columns(2)
                    with col1:
                        st.markdown(f"- **创建人:** {pi.creator.name if pi.creator else 'N/A'}")
                        st.markdown(f"- **创建时间:** {pi.created_at.strftime('%Y-%m-%d %H:%M')}")
                    with col2:
                        st.markdown(f"- **交货地址:** {pi.delivery_address or 'N/A'}")
                        st.markdown(f"- **交货日期:** {pi.delivery_date or 'N/A'}")

                    # 显示产品明细
                    if pi.items:
                        st.markdown("#### 产品明细")
                        items = json.loads(pi.items)
                        for item in items:
                            st.markdown(f"- {item.get('product_name', 'N/A')} ({item.get('sku', 'N/A')}): {item.get('quantity', 0)} x ${item.get('unit_price', 0):,.2f} = ${item.get('amount', 0):,.2f}")
                        st.markdown(f"**总金额:** ${pi.total_amount:,.2f}")

                    if pi.confirm_attachments:
                        st.markdown("#### 客户确认附件")
                        attachments = json.loads(pi.confirm_attachments)
                        for att in attachments:
                            st.markdown(f"- {att}")

                    st.markdown("---")
                    col1, col2 = st.columns(2)
                    with col1:
                        if st.button("✅ 批准", key=f"approve_pi_{pi.id}", type="primary"):
                            try:
                                approve_pi(session, pi.id, st.session_state.current_user.get("id"))
                                st.success("✅ 已批准，订单已自动创建")
                                st.rerun()
                            except ValueError as e:
                                st.error(f"❌ {str(e)}")

                    with col2:
                        if st.button("❌ 拒绝", key=f"reject_pi_{pi.id}"):
                            st.session_state[f"show_reject_pi_{pi.id}"] = True
                            st.rerun()

                    if st.session_state.get(f"show_reject_pi_{pi.id}"):
                        reject_reason = st.text_input("拒绝原因", key=f"reject_reason_pi_{pi.id}")
                        if st.button("确认拒绝", key=f"confirm_reject_pi_{pi.id}"):
                            reject_pi(session, pi.id, st.session_state.current_user.get("id"), reject_reason)
                            st.success("✅ 已拒绝")
                            st.rerun()

    # 三大单审批
    with tab3:
        pending_docs = session.query(Order).filter(
            Order.status == 'documents_generated'
        ).all()

        if not pending_docs:
            st.info("暂无待审批三大单")
        else:
            for order in pending_docs:
                with st.expander(f"⏳ **{order.order_no}** - {order.customer.name if order.customer else 'N/A'}", expanded=True):
                    st.markdown(f"- 订单金额: ${order.total_amount:,.2f}")

                    # 显示三大单
                    documents = session.query(OrderDocument).filter(
                        OrderDocument.order_id == order.id,
                        OrderDocument.document_type.in_(['PL', 'CI', 'customs_declaration'])
                    ).all()

                    for doc in documents:
                        st.markdown(f"- {doc.document_type}: {doc.document_no}")

                    col1, col2 = st.columns(2)
                    with col1:
                        if st.button("✅ 批准", key=f"approve_docs_{order.id}", type="primary"):
                            approve_documents(session, order.id, st.session_state.current_user.get("id"))
                            st.success("已批准")
                            st.rerun()

                    with col2:
                        if st.button("❌ 拒绝", key=f"reject_docs_{order.id}"):
                            st.session_state[f"show_reject_docs_{order.id}"] = True
                            st.rerun()

                    if st.session_state.get(f"show_reject_docs_{order.id}"):
                        reject_reason = st.text_input("拒绝原因", key=f"reject_reason_docs_{order.id}")
                        if st.button("确认拒绝", key=f"confirm_reject_docs_{order.id}"):
                            reject_documents(session, order.id, st.session_state.current_user.get("id"), reject_reason)
                            st.success("已拒绝")
                            st.rerun()

    session.close()


def render_order_management():
    """Manager - 订单管理"""
    st.title("📋 订单管理")

    session = get_session()

    orders = session.query(Order).order_by(Order.created_at.desc()).all()

    st.markdown(f"**共 {len(orders)} 个订单**")

    for order in orders:
        status_text = {
            'created': '已创建',
            'oqc_submitted': 'OQC已提交',
            'production_confirmed': '生产已确认',
            'documents_generated': '单据已生成',
            'documents_approved': '单据已通过',
            'documents_rejected': '单据被拒绝',
            'payment_confirmed': '货款已确认',
            'ready_to_ship': '可发货',
            'shipped': '已发货',
            'delivered': '已签收',
            'completed': '已完成'
        }.get(order.status, order.status)

        with st.expander(f"📦 **{order.order_no}** - {order.customer.name if order.customer else 'N/A'} - ${order.total_amount:,.2f} - {status_text}"):
            # 流程时间轴
            st.markdown("#### 订单流程")
            render_order_timeline(order.status)
            st.markdown("---")

            col1, col2 = st.columns(2)
            with col1:
                st.markdown(f"- **客户:** {order.customer.name if order.customer else 'N/A'}")
                st.markdown(f"- **订单日期:** {order.order_date}")
                st.markdown(f"- **状态:** {status_text}")
            with col2:
                st.markdown(f"- **预计交付期:** {order.expected_delivery_date or 'N/A'}")
                st.markdown(f"- **OQC报告:** {'已提交' if order.oqc_report_path else '未提交'}")

            # 订单明细
            if order.items:
                st.markdown("#### 产品明细")
                for item in order.items:
                    st.markdown(f"- {item.product_name} ({item.sku}): {item.quantity} x ${item.unit_price:,.2f} = ${item.amount:,.2f}")

    session.close()


def render_statistics():
    """Manager - 数据统计"""
    st.title("📊 数据统计")

    session = get_session()

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        customer_count = session.query(Customer).filter(Customer.status == 'active').count()
        st.metric("活跃客户", customer_count)
    with col2:
        order_count = session.query(Order).count()
        st.metric("总订单数", order_count)
    with col3:
        total_amount = sum(o.total_amount or 0 for o in session.query(Order).all())
        st.metric("总销售额", f"${total_amount:,.0f}")
    with col4:
        pending_approvals = session.query(CustomerApproval).filter(CustomerApproval.status == 'pending').count()
        pending_approvals += session.query(PIRecord).filter(PIRecord.status == 'confirmed').count()
        st.metric("待审批", pending_approvals)

    session.close()


# ==================== 供应链页面 ====================

def render_order_tasks():
    """供应链 - 订单任务"""
    st.title("🏭 订单任务")

    session = get_session()
    current_user = st.session_state.get("current_user", {})

    # 待提交OQC的订单
    orders = session.query(Order).filter(
        Order.status == 'created'
    ).all()

    if not orders:
        st.info("暂无待处理订单")
    else:
        for order in orders:
            with st.expander(f"📦 **{order.order_no}** - {order.customer.name if order.customer else 'N/A'} - ${order.total_amount:,.2f}"):
                # 流程进度
                render_order_timeline(order.status)
                st.markdown("---")

                st.markdown(f"- **客户:** {order.customer.name if order.customer else 'N/A'}")
                st.markdown(f"- **订单日期:** {order.order_date}")
                st.markdown(f"- **交货地址:** {order.delivery_address or 'N/A'}")

                # 订单明细
                if order.items:
                    st.markdown("#### 产品明细")
                    for item in order.items:
                        st.markdown(f"- {item.product_name} ({item.sku}): {item.quantity}")

                st.markdown("#### 提交OQC和预计交付期")

                with st.form(f"submit_oqc_{order.id}"):
                    oqc_file = st.file_uploader("上传OQC报告", type=['pdf'], key=f"oqc_file_{order.id}")
                    expected_date = st.date_input("预计交付日期", key=f"expected_date_{order.id}")

                    if st.form_submit_button("提交", type="primary"):
                        if oqc_file and expected_date:
                            # 保存文件（简化版）
                            oqc_path = f"uploads/oqc_{order.id}.pdf"
                            submit_oqc_and_delivery_date(session, order.id, oqc_path, expected_date, current_user.get("id"))
                            st.success("✅ 已提交")
                            st.rerun()
                        else:
                            st.error("❌ 请上传OQC报告并选择预计交付日期")

    # 已确认生产的订单（可生成三大单）
    confirmed_orders = session.query(Order).filter(
        Order.status == 'production_confirmed'
    ).all()

    if confirmed_orders:
        st.markdown("---")
        st.markdown("### 可生成三大单的订单")

        for order in confirmed_orders:
            with st.expander(f"📦 **{order.order_no}** - {order.customer.name if order.customer else 'N/A'}"):
                render_order_timeline(order.status)
                if st.button("📄 一键生成三大单", key=f"generate_docs_{order.id}", type="primary"):
                    generate_three_documents(session, order.id, current_user.get("id"))
                    st.success("✅ 三大单已生成")
                    st.rerun()

    session.close()


def render_shipping_management():
    """供应链 - 发货管理"""
    st.title("🚚 发货管理")

    session = get_session()
    current_user = st.session_state.get("current_user", {})

    # 可发货订单
    orders = session.query(Order).filter(
        Order.status == 'ready_to_ship'
    ).all()

    if not orders:
        st.info("暂无可发货订单")
        st.markdown("**发货条件:**")
        st.markdown("1. 三大单已审核通过")
        st.markdown("2. 财务已确认货款 或 财务批准账期发货")
        st.markdown("---")
        st.warning("⚠️ 有账期的客户需要财务先选择「允许账期发货」才能发货")
    else:
        for order in orders:
            customer = order.customer
            has_credit = customer and customer.payment_days and customer.payment_days > 0

            with st.expander(f"📦 **{order.order_no}** - {customer.name if customer else 'N/A'} - ${order.total_amount:,.2f}{' [账期客户]' if has_credit else ''}"):
                # 流程进度
                render_order_timeline(order.status)
                st.markdown("---")

                col1, col2 = st.columns(2)
                with col1:
                    st.markdown(f"- **客户:** {customer.name if customer else 'N/A'}")
                    st.markdown(f"- **订单日期:** {order.order_date}")
                    if has_credit:
                        st.markdown(f"- **账期:** {customer.payment_days}天")
                with col2:
                    st.markdown(f"- **交货地址:** {order.delivery_address or 'N/A'}")
                    if has_credit:
                        st.markdown(f"- **信用等级:** {customer.credit_level}")

                # 订单明细
                if order.items:
                    st.markdown("#### 产品明细")
                    for item in order.items:
                        st.markdown(f"- {item.product_name} ({item.sku}): {item.quantity}")

                # 发货表单
                st.markdown("#### 发货信息")
                with st.form(f"ship_form_{order.id}"):
                    col1, col2 = st.columns(2)
                    with col1:
                        departure_date = st.date_input("离港日期", value=date.today())
                    with col2:
                        departure_time = st.time_input("离港时间", value=datetime.now().time())

                    # 显示账期计算预览
                    if has_credit:
                        from datetime import timedelta
                        payment_days = max(1, int(customer.payment_days))
                        preview_due_date = departure_date + timedelta(days=payment_days)
                        st.info(f"📅 账期计算预览：离港日期 {departure_date} + {payment_days}天 = 到期日 {preview_due_date}")

                    if st.form_submit_button("🚚 确认发货", type="primary"):
                        departure_datetime = datetime.combine(departure_date, departure_time)
                        ship_order(session, order.id, current_user.get("id"), departure_datetime)
                        st.success("✅ 已发货")
                        if has_credit:
                            st.info(f"账期到期日已设定，请财务在回款管理中跟踪")
                        st.rerun()

    session.close()


def render_inventory():
    """供应链 - 库存查看"""
    st.title("📦 库存查看")

    session = get_session()

    products = session.query(Product).filter(Product.status == 'active').all()

    if not products:
        st.info("暂无产品，请联系管理员添加")
    else:
        # 汇总统计
        total_products = len(products)
        low_stock = len([p for p in products if p.stock < 100])
        out_of_stock = len([p for p in products if p.stock == 0])

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("产品总数", total_products)
        with col2:
            st.metric("低库存(<100)", low_stock)
        with col3:
            st.metric("缺货", out_of_stock)

        st.markdown("---")

        for product in products:
            stock_status = "🟢" if product.stock >= 100 else ("🟡" if product.stock > 0 else "🔴")
            col1, col2, col3 = st.columns([3, 1, 1])
            with col1:
                st.markdown(f"{stock_status} **{product.name}** ({product.sku})")
            with col2:
                st.markdown(f"库存: **{product.stock}**")
            with col3:
                st.markdown(f"单价: ${product.standard_price:,.2f}")

    session.close()


# ==================== 财务页面 ====================

def render_payment_confirmation():
    """财务 - 货款确认"""
    st.title("💰 货款确认")

    session = get_session()
    current_user = st.session_state.get("current_user", {})

    orders = session.query(Order).filter(
        Order.status.in_(['created', 'oqc_submitted', 'production_confirmed', 'documents_generated', 'documents_approved', 'payment_confirmed', 'ready_to_ship'])
    ).order_by(Order.created_at.desc()).all()

    if not orders:
        st.info("暂无订单")
    else:
        for order in orders:
            customer = order.customer
            has_credit = customer and customer.payment_days and customer.payment_days > 0

            # 检查是否已确认货款
            payment_confirm = session.query(PaymentConfirm).filter(
                PaymentConfirm.order_id == order.id
            ).first()

            # 检查是否已批准账期发货
            credit_approved = order.payment_status in ['on_credit', 'paid']

            if payment_confirm:
                status_text = "已确认货款"
            elif credit_approved:
                status_text = "已批准账期"
            else:
                status_text = "待确认"

            credit_label = " [账期客户]" if has_credit else ""

            with st.expander(f"📦 **{order.order_no}** - {customer.name if customer else 'N/A'} - ${order.total_amount:,.2f}{credit_label} - {status_text}"):
                col1, col2 = st.columns(2)
                with col1:
                    st.markdown(f"- **订单日期:** {order.order_date}")
                    st.markdown(f"- **订单金额:** ${order.total_amount:,.2f}")
                with col2:
                    if has_credit:
                        st.markdown(f"- **账期:** {customer.payment_days}天")
                        st.markdown(f"- **信用等级:** {customer.credit_level}")
                    else:
                        st.markdown(f"- **付款状态:** {status_text}")

                if payment_confirm:
                    st.success(f"✅ 货款已确认 - 确认时间: {payment_confirm.confirmed_at.strftime('%Y-%m-%d %H:%M')}")
                elif credit_approved:
                    st.success(f"✅ 已批准账期发货 - 订单可发货")
                else:
                    # 无账期客户 - 正常货款确认
                    if not has_credit:
                        st.markdown("#### 确认货款")

                        with st.form(f"confirm_payment_{order.id}"):
                            confirm_type = st.radio("确认类型", ["收到款项", "信用额度"])
                            amount = st.number_input("金额", min_value=0.0, value=float(order.total_amount))
                            payment_date = st.date_input("付款日期")
                            bank_reference = st.text_input("银行流水号")
                            remarks = st.text_area("备注")

                            if st.form_submit_button("确认", type="primary"):
                                confirm_payment(
                                    session,
                                    order.id,
                                    'payment_received' if confirm_type == "收到款项" else 'credit_approved',
                                    current_user.get("id"),
                                    amount=amount,
                                    currency=order.currency,
                                    payment_date=payment_date,
                                    bank_reference=bank_reference,
                                    remarks=remarks
                                )
                                st.success("✅ 货款已确认")
                                st.rerun()
                    else:
                        # 有账期客户 - 两种选择
                        st.markdown("#### 账期客户处理方式")

                        tab_a, tab_b = st.tabs(["💵 正常货款录入", "🚚 允许账期发货"])

                        # 正常货款录入
                        with tab_a:
                            st.info("客户已付款，录入货款信息")
                            with st.form(f"confirm_payment_credit_{order.id}"):
                                amount = st.number_input("收款金额", min_value=0.0, value=float(order.total_amount))
                                payment_date = st.date_input("付款日期", value=date.today())
                                bank_reference = st.text_input("银行流水号")

                                if st.form_submit_button("确认收款", type="primary"):
                                    confirm_payment(
                                        session,
                                        order.id,
                                        'payment_received',
                                        current_user.get("id"),
                                        amount=amount,
                                        currency=order.currency,
                                        payment_date=payment_date,
                                        bank_reference=bank_reference,
                                        remarks='账期客户正常付款'
                                    )
                                    st.success("✅ 货款已确认")
                                    st.rerun()

                        # 允许账期发货
                        with tab_b:
                            st.warning(f"⚠️ 允许账期发货后，订单将进入回款管理，需在离港后{customer.payment_days}天内完成回款")
                            st.markdown(f"- **账期天数:** {customer.payment_days}天")
                            st.markdown(f"- **信用等级:** {customer.credit_level}")

                            with st.form(f"allow_credit_{order.id}"):
                                st.markdown("**确认允许账期发货？**")
                                remarks = st.text_area("备注（可选）")

                                if st.form_submit_button("✅ 确认允许账期发货", type="primary"):
                                    # 标记订单为账期状态，允许发货
                                    order.payment_status = 'on_credit'
                                    order.status = 'ready_to_ship'

                                    history = OrderStatusHistory(
                                        order_id=order.id,
                                        status='ready_to_ship',
                                        remark=f'财务批准账期发货，账期{customer.payment_days}天',
                                        updated_by=current_user.get("id")
                                    )
                                    session.add(history)
                                    session.commit()

                                    st.success("✅ 已批准账期发货，订单进入回款管理")
                                    st.rerun()

    session.close()


def render_payment_management():
    """财务 - 回款管理"""
    st.title("💵 回款管理")

    session = get_session()
    current_user = st.session_state.get("current_user", {})

    tab1, tab2 = st.tabs(["账期回款确认", "回款记录"])

    # 账期回款确认
    with tab1:
        st.markdown("### 账期订单回款确认")

        # 查询账期中的订单
        credit_orders = session.query(Order).filter(
            Order.payment_status.in_(['on_credit', 'overdue'])
        ).order_by(Order.due_date).all()

        if not credit_orders:
            st.info("暂无账期订单")
        else:
            for order in credit_orders:
                customer = order.customer
                is_overdue = order.payment_status == 'overdue'
                status_icon = "🚨" if is_overdue else "⏰"

                with st.expander(f"{status_icon} **{order.order_no}** - {customer.name if customer else 'N/A'} - ${order.total_amount:,.2f} - 到期: {order.due_date}"):
                    col1, col2 = st.columns(2)
                    with col1:
                        st.markdown(f"- **订单日期:** {order.order_date}")
                        st.markdown(f"- **离港日期:** {order.departure_date.strftime('%Y-%m-%d %H:%M') if order.departure_date else 'N/A'}")
                        st.markdown(f"- **到期日期:** {order.due_date}")
                    with col2:
                        st.markdown(f"- **账期天数:** {customer.payment_days if customer else 'N/A'}天")
                        if is_overdue:
                            days_overdue = (date.today() - order.due_date).days
                            st.error(f"🔴 已逾期 {days_overdue} 天")
                        else:
                            days_left = (order.due_date - date.today()).days
                            st.markdown(f"- **剩余天数:** {days_left}天")

                    st.markdown("#### 确认回款")

                    with st.form(f"confirm_credit_payment_{order.id}"):
                        amount = st.number_input("回款金额", min_value=0.0, value=float(order.total_amount))
                        payment_date = st.date_input("付款日期", value=date.today())
                        bank_reference = st.text_input("银行流水号")

                        if st.form_submit_button("确认回款", type="primary"):
                            confirm_payment_and_close_credit(
                                session,
                                order.id,
                                current_user.get("id"),
                                amount=amount,
                                payment_date=payment_date,
                                bank_reference=bank_reference
                            )
                            st.success("✅ 回款已确认，账期已解除")
                            st.rerun()

    # 回款记录
    with tab2:
        st.markdown("### 回款记录列表")

        payment_confirms = session.query(PaymentConfirm).order_by(PaymentConfirm.confirmed_at.desc()).all()

        if not payment_confirms:
            st.info("暂无回款记录")
        else:
            for payment in payment_confirms:
                order = payment.order
                with st.expander(f"💰 **{order.order_no if order else 'N/A'}** - ${payment.amount:,.2f} - {payment.confirmed_at.strftime('%Y-%m-%d %H:%M')}"):
                    col1, col2 = st.columns(2)
                    with col1:
                        st.markdown(f"- **确认类型:** {'收到款项' if payment.confirm_type == 'payment_received' else '信用额度'}")
                        st.markdown(f"- **金额:** ${payment.amount:,.2f} {payment.currency}")
                        st.markdown(f"- **付款日期:** {payment.payment_date or 'N/A'}")
                    with col2:
                        st.markdown(f"- **银行流水号:** {payment.bank_reference or 'N/A'}")
                        st.markdown(f"- **确认人:** {payment.confirmer.name if payment.confirmer else 'N/A'}")
                        st.markdown(f"- **备注:** {payment.remarks or 'N/A'}")

    session.close()


# ==================== 系统管理员页面 ====================

def render_user_management():
    """管理员 - 用户管理"""
    st.title("👥 用户管理")

    session = get_session()

    tab1, tab2 = st.tabs(["用户列表", "新增用户"])

    with tab1:
        users = session.query(User).all()

        for user in users:
            st.markdown(f"👤 **{user.name}** ({user.username}) - {ROLES.get(user.role, user.role)}")

    with tab2:
        with st.form("add_user"):
            col1, col2 = st.columns(2)
            with col1:
                new_username = st.text_input("用户名 *")
                new_name = st.text_input("姓名 *")

            with col2:
                new_password = st.text_input("密码 *", type="password", value="123456")
                new_role = st.selectbox("角色 *", list(ROLES.keys()), format_func=lambda x: ROLES.get(x, x))

            if st.form_submit_button("创建用户", type="primary"):
                if not new_username or not new_name or not new_password:
                    st.error("请填写所有必填项")
                else:
                    existing = session.query(User).filter(User.username == new_username).first()
                    if existing:
                        st.error("用户名已存在")
                    else:
                        new_user = User(
                            username=new_username,
                            password=new_password,
                            name=new_name,
                            role=new_role
                        )
                        session.add(new_user)
                        session.commit()
                        st.success(f"用户创建成功: {new_name}")
                        st.rerun()

    session.close()


def render_product_management():
    """管理员 - 产品管理"""
    st.title("🧪 产品管理")

    session = get_session()

    tab1, tab2 = st.tabs(["产品列表", "新增产品"])

    with tab1:
        products = session.query(Product).order_by(Product.created_at.desc()).all()

        for product in products:
            st.markdown(f"📦 **{product.name}** ({product.sku}) - ${product.standard_price:,.2f} - 库存: {product.stock}")

    with tab2:
        with st.form("add_product"):
            col1, col2 = st.columns(2)
            with col1:
                new_sku = st.text_input("SKU *")
                new_name = st.text_input("产品名称 *")

            with col2:
                new_price = st.number_input("单价 *", value=0.0, min_value=0.0)
                new_stock = st.number_input("库存", value=0, min_value=0)

            if st.form_submit_button("创建产品", type="primary"):
                if not new_sku or not new_name:
                    st.error("请填写必填项(SKU、产品名称)")
                else:
                    existing = session.query(Product).filter(Product.sku == new_sku).first()
                    if existing:
                        st.error("SKU已存在")
                    else:
                        new_product = Product(
                            sku=new_sku,
                            name=new_name,
                            standard_price=new_price,
                            stock=new_stock,
                            status="active"
                        )
                        session.add(new_product)
                        session.commit()
                        st.success(f"产品创建成功: {new_name}")
                        st.rerun()

    session.close()


def render_system_config():
    """管理员 - 系统配置"""
    st.title("⚙️ 系统配置")

    session = get_session()

    st.markdown("### 数据库管理")

    col1, col2, col3 = st.columns(3)
    with col1:
        user_count = session.query(User).count()
        st.metric("用户数", user_count)
    with col2:
        customer_count = session.query(Customer).count()
        st.metric("客户数", customer_count)
    with col3:
        order_count = session.query(Order).count()
        st.metric("订单数", order_count)

    st.markdown("---")

    st.markdown("### 数据库重置")
    st.warning("⚠️ 危险操作: 重置数据库将清空所有数据!")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("🔄 重置为空白状态", type="secondary", use_container_width=True):
            st.session_state.show_reset_empty = True

    with col2:
        if st.button("📊 重置并加载演示数据", type="secondary", use_container_width=True):
            st.session_state.show_reset_demo = True

    if st.session_state.get("show_reset_empty"):
        st.error("⚠️ 确认要重置为空白状态吗?")
        col1, col2 = st.columns(2)
        with col1:
            if st.button("✅ 确认", type="primary"):
                reset_database(load_demo=False)
                st.success("✅ 数据库已重置为空白状态!")
                st.session_state.show_reset_empty = False
                st.rerun()
        with col2:
            if st.button("❌ 取消"):
                st.session_state.show_reset_empty = False
                st.rerun()

    if st.session_state.get("show_reset_demo"):
        st.error("⚠️ 确认要加载演示数据吗?")
        col1, col2 = st.columns(2)
        with col1:
            if st.button("✅ 确认", type="primary"):
                reset_database(load_demo=True)
                st.success("✅ 数据库已重置并加载演示数据!")
                st.session_state.show_reset_demo = False
                st.rerun()
        with col2:
            if st.button("❌ 取消"):
                st.session_state.show_reset_demo = False
                st.rerun()

    session.close()


# ==================== 仪表盘 ====================

def render_dashboard():
    """渲染仪表盘"""
    current_user = st.session_state.get("current_user", {})
    role = current_user.get("role", "")

    st.title(f"📊 {ROLE_PAGES.get(role, {}).get('name', '')}工作台")
    st.markdown(f"欢迎，**{current_user.get('name', '')}**！")
    st.markdown("---")

    st.info("请从左侧菜单选择功能")


# ==================== 主函数 ====================

def main():
    init_session_state()

    if not st.session_state.logged_in:
        render_login_page()
    else:
        render_sidebar()
        render_page_content()


if __name__ == "__main__":
    main()
